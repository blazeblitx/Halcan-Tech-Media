from django import forms
from django.shortcuts import render,redirect,get_object_or_404
from django.http import Http404
from django.contrib.auth import authenticate,login,logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError,PermissionDenied
from django.forms import modelform_factory
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.views.decorators.debug import sensitive_post_parameters

from . import access, clients, crm, portal, offerings
from .models import Activity, Audit, Company, Cycle, Deliverable, Enquiry, Invite, Lead, Profile
from operations.models import Package, QuotaItem


def audit(r, action):
    Audit.objects.create(actor=r.user, action=action)


class EnquiryForm(forms.ModelForm):
    class Meta:
        model = Enquiry
        fields = ['name', 'email', 'business', 'service', 'selected_package', 'brief']
        labels = {'name': 'Your name', 'email': 'Email address', 'business': 'Business (optional)',
                  'service': 'Service (optional)', 'selected_package': 'Package (optional)', 'brief': 'What do you want to achieve?'}
        widgets = {
            'name': forms.TextInput(attrs={'autocomplete': 'name'}),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
            'business': forms.TextInput(attrs={'autocomplete': 'organization'}),
            'brief': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Share your goals, audience and timeline.'}),
        }


def public(r, page='home'):
    plans = clients.catalogue().prefetch_related('packageservice_set__service', 'instalment_rules')
    form = EnquiryForm(r.POST if r.method == 'POST' else None)
    field = form.fields['selected_package']
    field.queryset = Package.objects.filter(pk__in=plans.values('package_id')).order_by('pk')
    field.empty_label = 'Help me choose'
    form.fields['service'].choices = [('', 'General enquiry'), *offerings.CHOICES]
    if r.method == 'GET':
        field.initial = r.GET.get('package')
        form.fields['service'].initial = r.GET.get('service')
        if page == 'discuss' and r.GET.get('service') == 'website-design':
            tier = offerings.WEBSITE_TIERS.get(r.GET.get('tier'))
            if tier:
                form.fields['brief'].initial = f'I’d like a quote for the {tier.name} website tier ({tier.project}).'
        elif page == 'discuss' and r.GET.get('interest') == 'business-analysis':
            form.fields['brief'].initial = 'I’d like to discuss business analyst services for my business.'
    profile = getattr(r.user, 'profile', None)
    company = profile.company if profile and profile.company_id and not r.user.is_superuser else None
    if company:
        if company.archived:
            raise PermissionDenied
        for key, value in [('business', company.name), ('email', r.user.email or r.user.username)]:
            form.fields[key].initial = value
            form.fields[key].disabled = True
        form.fields['business'].label = 'Business'
        form.instance.company = company
    if r.method == 'POST':
        page = 'discuss'
        if form.is_valid():
            form.save()
            messages.success(r, 'Enquiry received. Our team will follow up by email.')
            return redirect('/workspace/#requests' if company else '/discuss/')
    return render(r, 'core/public.html', {
        'page': page, 'plans': plans, 'form': form, 'company': company,
        'website_tiers': offerings.WEBSITE_TIERS,
    })


@sensitive_post_parameters('password')
def signin(r):
    if r.method == 'POST':
        email = r.POST.get('email', '').strip().lower()
        identity = access.identity(email).first() if email else None
        user = authenticate(r, username=identity.username if identity else email,
                            password=r.POST.get('password', ''))
        if user:
            if user.is_superuser:
                Profile.objects.get_or_create(user=user)
            profile = Profile.objects.select_related('company').filter(user=user).first()
            if profile and not profile.approval_pending and not (
                profile.company_id and (profile.company.archived or profile.sales or profile.delivery or user.is_superuser)
            ):
                login(r, user)
                return redirect('/workspace/')
        messages.error(r, 'Sign-in failed. Check your credentials and confirm access with your administrator.')
    return render(r, 'core/signin.html')

@login_required
def signout(r):
 if r.method=='POST': logout(r)
 return redirect('/')
def scope(r):
 u=r.user
 if u.is_superuser: return Deliverable.objects.all()
 p=u.profile
 if p.company_id: return Deliverable.objects.filter(cycle__company_id=p.company_id)
 return Deliverable.objects.filter(assignee=u) if p.delivery else Deliverable.objects.none()
@login_required
def workspace(r, section=None):
    if r.path.startswith('/admin') and not r.user.is_superuser:
        raise PermissionDenied
    if r.user.is_superuser and not hasattr(r.user, 'profile'):
        Profile.objects.create(user=r.user)
    if not hasattr(r.user, 'profile') or r.user.profile.approval_pending:
        raise PermissionDenied
    if r.user.profile.company_id and r.user.profile.company.archived:
        raise PermissionDenied
    profile = r.user.profile
    admin = r.user.is_superuser
    if section is None and admin:
        # Keep old bookmarked filters useful without stacking the sections.
        old_filter = r.GET.get('filter')
        section = 'delivery' if old_filter in ('overdue', 'approval') else 'sales' if old_filter in ('followup', *crm.STAGES) else 'overview'
    section = section or 'overview'
    if section not in portal.SECTIONS:
        raise Http404
    if not admin and section != 'overview':
        permitted = ((section in ('sales', 'enquiries') and crm.allowed(r.user))
                     or (section == 'delivery' and (profile.company_id or profile.delivery)))
        if not permitted:
            raise PermissionDenied
    data = portal.context(r, scope(r))
    if not admin and not profile.company_id:
        data['earnings'] = r.user.earnings.filter(status='Approved', kind__in=['payroll','commission'])
    data.update(section=section, section_title=portal.SECTIONS[section], workspace_tabs=portal.SECTIONS.items() if admin else ())
    return render(r, 'core/workspace.html', data)


@login_required
def item(r,pk):
 d=get_object_or_404(scope(r),pk=pk); client=bool(r.user.profile.company_id) and not r.user.is_superuser
 fields=['comment'] if client else ['status','review_url','published_url','edits_complete','comment','internal_notes']
 F=modelform_factory(Deliverable,fields=fields); f=F(r.POST or None,instance=d)
 if r.method=='POST' and f.is_valid():
  obj=f.save(commit=False)
  if client:
   if d.status!='In Review': raise PermissionDenied
   action=r.POST.get('decision')
   if action not in ['Approved','Changes Requested']: raise PermissionDenied
   if action=='Changes Requested' and not obj.comment.strip(): f.add_error('comment','Tell us what needs changing.')
   else: obj.status=action
  if obj.status=='Published' and not obj.published_url: f.add_error('published_url','Add the published link first.')
  if not f.errors: obj.save(); audit(r,f'Deliverable {d.pk}: {obj.status}'); messages.success(r,'Deliverable updated.'); return redirect('/workspace/delivery/')
 return render(r,'core/form.html',{'form':f,'title':d.title,'client':client,'record':d})
@login_required
def edit(r, kind, pk=0):
    admin = r.user.is_superuser
    models = {'company': Company, 'cycle': Cycle, 'deliverable': Deliverable,
              'activity': Activity, 'lead': Lead, 'enquiry': Enquiry}
    is_sales = kind in ('activity', 'lead', 'enquiry')
    if kind not in models or not admin and not (is_sales and crm.allowed(r.user)):
        raise PermissionDenied
    if kind == 'enquiry' and not pk:
        raise PermissionDenied
    model = models[kind]
    obj = get_object_or_404(model, pk=pk) if pk else None
    if is_sales:
        form = crm.edit_form(r, kind, obj)
    else:
        if kind == 'company' and not pk:
            return redirect('client-new')
        if kind == 'cycle' and not pk:
            messages.info(r, 'Choose a package on the client roster to start a service period.')
            return redirect('clients')
        if kind == 'cycle' and (hasattr(obj, 'subscription') or obj.company.archived):
            raise PermissionDenied
        if kind == 'company' and obj.archived:
            raise PermissionDenied
        fields = {
            'company': ['name', 'contact', 'manager', 'billing', 'internal_notes', 'update'],
            'cycle': ['plan', 'fee', 'reels', 'graphics', 'platforms', 'start', 'end', 'quota_basis', 'inclusions'],
            'deliverable': ['cycle', 'title', 'kind', 'platform', 'assignee', 'due', 'priority'],
        }[kind]
        widgets = {name: forms.DateInput(attrs={'type': 'date'}) for name in ('due', 'start', 'end')}
        form_class = modelform_factory(model, fields=fields, widgets=widgets)
        form = form_class(r.POST if r.method == 'POST' else None, instance=obj)
        if kind == 'deliverable':
            form.fields['cycle'].queryset = Cycle.objects.filter(
                Q(subscription__isnull=True) | Q(subscription__active=True), company__archived=False)
            form.fields['assignee'].queryset = User.objects.filter(
                is_active=True, profile__company__isnull=True, profile__delivery=True)
    if r.method == 'POST' and form.is_valid():
        if kind == 'cycle' and form.cleaned_data['end'] < form.cleaned_data['start']:
            form.add_error('end', 'The end date cannot precede the start.')
        else:
            with transaction.atomic():
                record = form.save(commit=False)
                if not admin and kind in ('activity', 'lead'):
                    record.owner = r.user
                record.save()
                audit(r, f'{kind} {record.pk} saved. Fields changed: {", ".join(form.changed_data)}')
            messages.success(r, 'Saved successfully.')
            target = {'lead': 'sales/#prospects', 'activity': 'sales/#call-log', 'enquiry': 'enquiries/', 'deliverable': 'delivery/', 'cycle': 'periods/'}
            return redirect('/clients/' if kind == 'company' else '/workspace/' + target.get(kind, ''))
    title = f'Edit {kind}' if pk else {'activity': 'Log calls', 'lead': 'Add lead'}.get(kind, f'New {kind}')
    return render(r, 'core/form.html', {'form': form, 'title': title, 'enquiry': obj if kind == 'enquiry' else None})


@login_required
def accounts(r, pk):
    access.require_admin(r.user)
    account = get_object_or_404(User.objects.select_related('profile__company'), pk=pk)
    initial = access.role_fields(account) if hasattr(account, 'profile') else {'admin': account.is_superuser}
    action = r.POST.get('action', 'suspend')
    editing = r.method == 'POST' and action == 'update'
    form = access.RoleForm(r.POST if editing else None, initial=initial)
    if r.method == 'POST' and (not editing or form.is_valid()):
        try:
            access.change_access(r.user, pk, action, form.cleaned_data if editing else None)
        except ValidationError as exc:
            messages.error(r, ' '.join(exc.messages))
        else:
            messages.success(r, f'Access updated for {account.username}.')
            return redirect('/accounts/')
    return render(r, 'core/account.html', {'account': account, 'form': form})


@login_required
def invite(r):
    access.require_admin(r.user)
    if r.method == 'POST' and 'revoke' in r.POST:
        with transaction.atomic():
            pk = r.POST['revoke']
            if not pk.isdecimal() or len(pk) > 18:
                raise PermissionDenied
            revoked = Invite.objects.filter(pk=pk, used=False).update(used=True)
            if revoked:
                audit(r, f'Invitation {pk} revoked')
        return redirect('/accounts/')
    form = access.InviteForm(r.POST if r.method == 'POST' else None)
    link = None
    if form.is_valid():
        try:
            link = access.issue_invite(r.user, form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(r, 'core/form.html', {'form': form, 'title': 'Create or replace invitation', 'link': link})


@sensitive_post_parameters('password')
def accept(r, token):
    try:
        access.redeem_invite(token, r.POST.get('password', '') if r.method == 'POST' else None)
    except ValidationError as exc:
        messages.error(r, ' '.join(exc.messages))
    else:
        if r.method == 'POST':
            messages.success(r, 'Password saved. Your administrator must approve access before you can sign in.')
            return redirect('/signin/')
    return render(r, 'core/signin.html', {'accept': True})


@login_required
def quota_item(r,pk):
 from operations.models import QuotaItem
 q=QuotaItem.objects.select_related('quota__cycle__company','assignee').filter(pk=pk)
 if not r.user.is_superuser:
  p=r.user.profile
  q=q.filter(quota__cycle__company=p.company) if p.company_id else q.filter(assignee=r.user) if p.delivery else q.none()
 item=get_object_or_404(q)
 client=not r.user.is_superuser and bool(r.user.profile.company_id)
 fields=[] if client else ['status','link','due']
 if r.user.is_superuser:fields.append('assignee')
 F=modelform_factory(QuotaItem,fields=fields);form=F(r.POST or None,instance=item)
 if r.user.is_superuser:
  form.fields['assignee'].queryset=User.objects.filter(is_active=True, profile__delivery=True, profile__company__isnull=True)
 if r.method=='POST':
  if client:
   if item.status!='Client Review':raise PermissionDenied
   decision=r.POST.get('decision')
   if decision not in ['Approved','Changes Requested']:raise PermissionDenied
   item.status=decision;item.save(update_fields=['status']);audit(r,f'Service item {item.pk}: {decision}');return redirect('/workspace/delivery/')
  if form.is_valid():
   obj=form.save(commit=False)
   if obj.status=='Published' and not obj.link:form.add_error('link','Add the published link first.')
   if not form.errors:obj.save();audit(r,f'Service item {obj.pk}: {obj.status}');return redirect('/workspace/delivery/')
 return render(r,'core/form.html',{'form':form,'title':item.title,'client':client,'record':item})

@login_required
def start_enquiry(r,pk):
 from operations.services import create_proposal_for_enquiry
 if not r.user.is_superuser:raise PermissionDenied
 if r.method!='POST':raise PermissionDenied
 enquiry=get_object_or_404(Enquiry,pk=pk)
 try:
  proposal=create_proposal_for_enquiry(enquiry,r.user)
  messages.success(r,f'Proposal {proposal.pk} prepared. Review scope, price and terms before recording acceptance.')
  return redirect('client-agreement', proposal.company_id, proposal.pk)
 except ValidationError as exc:
  messages.error(r,str(exc));return redirect('/admin/')
