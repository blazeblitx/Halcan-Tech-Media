"""Admin client management. A package change always goes through a proposal."""
from calendar import monthrange
from datetime import timedelta
from functools import wraps

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Max, OuterRef, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from operations.models import PackageVersion, Proposal, Subscription
from operations.services import activate, generate_invoices

from .access import require_admin, revoke_sessions
from .models import Audit, Company, Cycle, Invite, Profile


def current_cycles(today=None):
    today = today or timezone.localdate()
    return Cycle.objects.filter(
        Q(subscription__isnull=True) | Q(subscription__active=True),
        company__archived=False, start__lte=today, end__gte=today,
    ).order_by('-start', '-pk')


def active_clients(today=None):
    return Company.objects.filter(pk__in=current_cycles(today).values('company_id'))


def admin_view(view):
    @login_required
    @require_http_methods(['GET', 'POST'])
    @wraps(view)
    def guarded(request, *args, **kwargs):
        require_admin(request.user)
        return view(request, *args, **kwargs)
    return guarded


@transaction.atomic
def set_archived(actor, pk, archive):
    require_admin(actor)
    company = get_object_or_404(Company.objects.select_for_update(), pk=pk)
    if company.archived == archive:
        return
    if archive:
        accounts = list(User.objects.select_for_update().filter(profile__company=company))
        if any(user.is_superuser for user in accounts):
            raise ValidationError('Move the administrator account off this company first.')
        ids = [user.pk for user in accounts]
        User.objects.filter(pk__in=ids).update(is_active=False)
        Profile.objects.filter(company=company).update(approval_pending=False)
        Invite.objects.filter(company=company, used=False).update(used=True)
        revoke_sessions(ids)
    company.archived = archive
    company.save(update_fields=['archived'])
    action = 'Archived' if archive else 'Restored'
    Audit.objects.create(actor=actor, action=f'{action} client {company.pk}')


def catalogue():
    current = PackageVersion.objects.filter(
        package__published=True, package__archived=False,
    ).values('package_id').annotate(latest=Max('number'))
    return PackageVersion.objects.filter(
        package__published=True, package__archived=False,
        number=current.filter(package_id=OuterRef("package_id")).values('latest')[:1],
    ).select_related('package').order_by('price', 'pk')


@transaction.atomic
def propose(actor, company_id, version_id):
    require_admin(actor)
    company = get_object_or_404(Company.objects.select_for_update(), pk=company_id, archived=False)
    version = get_object_or_404(catalogue().select_for_update(), pk=version_id)
    standard = dict(
        company=company, version=version, owner=actor, accepted_at=None, enquiry=None,
        negotiated_price=version.price, scope=version.inclusions, terms=version.terms,
        custom_reels=None, custom_graphics=None, custom_platforms='', custom_services=[],
    )
    proposal = Proposal.objects.filter(**standard).first()
    if not proposal:
        proposal = Proposal.objects.create(**standard)
        Audit.objects.create(actor=actor, action=f'Prepared proposal {proposal.pk} for client {company.pk}')
    return proposal


@transaction.atomic
def add_client(actor, form):
    require_admin(actor)
    company = form.save()
    Audit.objects.create(actor=actor, action=f'Added client {company.pk}')
    version = form.cleaned_data['package']
    proposal = propose(actor, company.pk, version.pk) if version else None
    return company, proposal


def _agreement(actor, company_id, proposal_id):
    require_admin(actor)
    company = get_object_or_404(Company.objects.select_for_update(), pk=company_id, archived=False)
    return get_object_or_404(Proposal.objects.select_for_update(), pk=proposal_id, company=company)


def _check_dates(company, start, end, subscription=None):
    if end < start:
        raise ValidationError('Choose an end date on or after the start date.')
    existing = Subscription.objects.filter(proposal__company=company, start__lte=end, end__gte=start)
    legacy = Cycle.objects.filter(company=company, start__lte=end, end__gte=start)
    if subscription:
        existing = existing.exclude(pk=subscription.pk)
    if existing.exists() or legacy.exists():
        raise ValidationError('This period overlaps existing service. Start after the current period ends.')


@transaction.atomic
def schedule(actor, company_id, proposal_id, start, end, confirmed):
    proposal = _agreement(actor, company_id, proposal_id)
    if hasattr(proposal, 'subscription'):
        raise ValidationError('This proposal already has a service period.')
    _check_dates(proposal.company, start, end)
    if not proposal.accepted_at:
        if not confirmed:
            raise ValidationError('Confirm that the client accepted this agreement first.')
        proposal.accepted_at = timezone.now()
        proposal.save()
    if not proposal.contract_snapshot:
        raise ValidationError('This older contract needs a reviewed snapshot before billing.')
    subscription = Subscription.objects.create(proposal=proposal, start=start, end=end)
    generate_invoices(subscription, actor)
    Audit.objects.create(actor=actor, action=f'Scheduled proposal {proposal.pk} for {start} to {end}')


@transaction.atomic
def start_service(actor, company_id, proposal_id, exception):
    proposal = _agreement(actor, company_id, proposal_id)
    sub = get_object_or_404(Subscription.objects.select_for_update(), proposal=proposal)
    if sub.active:
        return
    _check_dates(proposal.company, sub.start, sub.end, sub)
    if exception:
        sub.advance_exception = exception
        sub.save(update_fields=['advance_exception'])
    activate(sub, actor)


class PackageChoice(forms.ModelChoiceField):
    def label_from_instance(self, version):
        return f'{version.package.name} · ₹{version.price:,.2f} / month · v{version.number}'


class ClientForm(forms.ModelForm):
    package = PackageChoice(queryset=catalogue(), required=False, empty_label='Choose later')

    class Meta:
        model = Company
        fields = ['name', 'contact', 'manager']
        labels = {'name': 'Business name', 'contact': 'Client email', 'manager': 'Account manager (optional)'}


class PackageForm(forms.Form):
    package = PackageChoice(queryset=catalogue(), empty_label='Choose a package')


class ScheduleForm(forms.Form):
    start = forms.DateField(label='Service starts', widget=forms.DateInput(attrs={'type': 'date'}))
    end = forms.DateField(label='Service ends', widget=forms.DateInput(attrs={'type': 'date'}))
    confirmed = forms.BooleanField(label='The client has accepted this agreement.', required=True)


class ActivationForm(forms.Form):
    exception = forms.CharField(
        label='Advance exception reason (optional)', required=False, max_length=400,
        help_text='Only enter a reason if you authorise work before the advance clears. This will be recorded.',
    )


@admin_view
def roster(request):
    today = timezone.localdate()
    active = active_clients(today)
    status = request.GET.get('status', 'all')
    companies = Company.objects.filter(archived=status == 'archived')
    if status == 'active':
        companies = active
    query = request.GET.get('q', '').strip()[:120]
    if query:
        companies = companies.filter(Q(name__icontains=query) | Q(contact__icontains=query))
    relevant = Proposal.objects.filter(
        Q(subscription__isnull=True) | Q(subscription__active=False) | Q(subscription__start__gt=today)
    ).select_related('version__package', 'subscription').order_by('-pk')
    companies = companies.prefetch_related(
        Prefetch('cycle_set', queryset=current_cycles(today), to_attr='live'),
        Prefetch('proposal_set', queryset=relevant, to_attr='upcoming'),
    ).order_by('name', 'pk')
    return render(request, 'core/clients.html', {
        'active_count': active.count(), 'total': Company.objects.filter(archived=False).count(),
        'companies': Paginator(companies, 20).get_page(request.GET.get('page')), 'q': query,
        'status': status,
    })


@admin_view
def new_client(request):
    form = ClientForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        company, proposal = add_client(request.user, form)
        messages.success(request, f'{company.name} added. Create a login separately when needed.')
        if proposal:
            return redirect('client-agreement', company.pk, proposal.pk)
        return redirect('clients')
    return render(request, 'core/client_form.html', {
        'form': form, 'title': 'Add client', 'submit': 'Add client',
        'note': 'Choosing a package prepares a proposal. This creates no login and sends no invitation.',
    })


@admin_view
def archive_client(request, pk, archive):
    company = get_object_or_404(Company, pk=pk)
    verb = 'Archive' if archive else 'Restore'
    if request.method == 'POST':
        try:
            set_archived(request.user, pk, archive)
            messages.success(request, f'{company.name} {verb.lower()}d.')
        except ValidationError as error:
            messages.error(request, ' '.join(error.messages))
        return redirect('clients')
    return render(request, 'core/client_form.html', {
        'company': company, 'title': f'{verb} client', 'submit': f'{verb} client',
        'note': ('This removes the client from active lists, signs out their users and revokes open invitations. '
                 'All agreements, balances and work history stay on file. Existing contracts continue.'
                 if archive else 'The client will return to the roster. Approve account access separately.'),
    })


@admin_view
def choose_package(request, pk):
    company = get_object_or_404(Company, pk=pk, archived=False)
    form = PackageForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        proposal = propose(request.user, pk, form.cleaned_data['package'].pk)
        return redirect('client-agreement', pk, proposal.pk)
    return render(request, 'core/client_form.html', {
        'company': company, 'title': 'Change package', 'form': form, 'submit': 'Review proposal',
        'live': current_cycles().filter(company=company),
        'note': 'The new package starts after the current service period and requires client acceptance.',
    })


def _next_period(company):
    today = timezone.localdate()
    last = company.cycle_set.aggregate(end=Max('end'))['end']
    scheduled = Subscription.objects.filter(proposal__company=company).aggregate(end=Max('end'))['end']
    start = max(d + timedelta(days=1) for d in (last, scheduled, today - timedelta(days=1)) if d)
    year, month = start.year + start.month // 12, start.month % 12 + 1
    next_month = start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))
    return {'start': start, 'end': next_month - timedelta(days=1)}


@admin_view
def agreement(request, pk, proposal_pk):
    proposal = get_object_or_404(
        Proposal.objects.select_related('company', 'subscription', 'version__package', 'terms'),
        pk=proposal_pk, company_id=pk, company__archived=False,
    )
    company = proposal.company
    sub = getattr(proposal, 'subscription', None)
    data = request.POST if request.method == 'POST' else None
    if sub and sub.active:
        return redirect('clients')
    if sub:
        form = ActivationForm(data)
        submit = 'Activate service'
    else:
        form = ScheduleForm(data, initial=_next_period(company))
        if proposal.accepted_at:
            del form.fields['confirmed']
        submit = 'Schedule and create invoices'
    if data is not None and data.get('step') != ('activate' if sub else 'schedule'):
        messages.error(request, 'This proposal has changed. Review the latest details before continuing.')
        return redirect('client-agreement', pk, proposal.pk)
    if data is not None and form.is_valid():
        try:
            fields = form.cleaned_data
            if sub:
                start_service(request.user, pk, proposal.pk, fields['exception'])
                messages.success(request, f'Service activated for {company.name} from {sub.start}.')
                return redirect('clients')
            schedule(request.user, pk, proposal.pk, fields['start'], fields['end'], fields.get('confirmed'))
            messages.success(request, 'Service scheduled. Review the invoices to activate work.')
            return redirect('client-agreement', pk, proposal.pk)
        except ValidationError as error:
            form.add_error(None, error)
    return render(request, 'core/client_form.html', {
        'company': company, 'proposal': proposal, 'subscription': sub,
        'title': 'Activate package' if sub else 'Review proposal', 'form': form, 'submit': submit,
    })


urlpatterns = [
    path('', roster, name='clients'),
    path('new/', new_client, name='client-new'),
    path('<int:pk>/package/', choose_package, name='client-package'),
    path('<int:pk>/package/<int:proposal_pk>/', agreement, name='client-agreement'),
    path('<int:pk>/archive/', archive_client, {'archive': True}, name='client-archive'),
    path('<int:pk>/restore/', archive_client, {'archive': False}, name='client-restore'),
]
