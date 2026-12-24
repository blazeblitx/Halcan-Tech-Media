from datetime import datetime
from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError
from django.http import Http404, HttpResponse
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from core.clients import admin_view
from core.models import Audit, Company
from operations.models import Subscription, Proposal
from operations.services import generate_invoices
from . import services
from .forms import EntryForm, PaymentForm, SettlementForm, StatementForm, PayeeForm
from .models import Entry, Evidence, KINDS, Payee
from .reports import invoices, month_start, report

TABS = {'overview':'Overview', 'payments':'Client payments', 'invoices':'Invoices',
        'founders':'Founder investments', 'expenses':'Expenses', 'payroll':'Payroll',
        'commissions':'Commissions', 'subscriptions':'Subscriptions', 'reserve':'Reserve fund',
        'gst':'GST', 'bank':'Bank reconciliation', 'reports':'Reports', 'audit':'Audit log'}
ACTIONS = {'founders':['capital','loan','repayment'], 'expenses':['expense'], 'payroll':['payroll'],
           'commissions':['commission'], 'subscriptions':['subscription'], 'reserve':['reserve','release'],
           'gst':['gst'], 'bank':['bank','opening'], 'payments':['payment']}
LABELS = {**KINDS, 'bank':'Statement line', 'payment':'Client payment'}


def finance_view(view):
    @never_cache
    @admin_view
    @wraps(view)
    def guarded(request, *args, **kwargs):
        services.guard(request.user)
        try:
            return view(request, *args, **kwargs)
        except OperationalError as exc:
            if 'database is locked' not in str(exc).lower():
                raise
            messages.error(request, 'The ledger is busy. Check the latest records before retrying.')
            return redirect('finance') if request.method == 'POST' else HttpResponse(
                'The ledger is busy. Please reload shortly.', status=503)
    return guarded


def month(request):
    try:
        m = datetime.strptime(request.GET.get('month',''),'%Y-%m').date()
        if 1901 <= m.year <= 9998:
            return m
    except ValueError:
        pass
    return month_start(timezone.localdate())


def layout(tab):
    return dict(tabs=TABS.items(), tab=tab, title=TABS[tab],
                actions=[(k, LABELS[k]) for k in ACTIONS.get(tab,[])])


def billing_setup():
    live = Company.objects.filter(is_demo=False,archived=False).order_by('name')
    return {
        'live_clients': live,
        'drafts': Proposal.objects.filter(company__in=live,subscription__isnull=True).select_related('company','version__package'),
        'unbilled': Subscription.objects.filter(proposal__company__in=live,invoice__isnull=True,
            proposal__accepted_at__isnull=False).select_related('proposal__company'),
        'awaiting_activation': Subscription.objects.filter(proposal__company__in=live,active=False,
            proposal__accepted_at__isnull=False,invoice__isnull=False).select_related('proposal__company').distinct(),
    }


@finance_view
@require_GET
def panel(request, tab='overview'):
    if tab not in TABS:
        raise Http404
    data = report(month(request))
    data.update(layout(tab))
    data['records'] = [e for e in data['entries'] if e.kind in ACTIONS.get(tab,())]
    if tab in ('invoices','payments'):
        if request.GET.get('client'):
            company = next((c['company'] for c in data['clients'] if str(c['company'].pk)==request.GET['client']),None)
            if not company:
                raise Http404
            data['selected'] = company
            data['bills'] = [i for i in data['bills'] if i.client==company]
            data['receipts'] = [p for p in data['receipts'] if p.invoice.client==company]
        if request.GET.get('status')=='overdue':
            data['bills'] = [i for i in data['bills'] if i.late]
            data['only_late'] = True
        if not data.get('selected'):
            data.update(billing_setup())
    if tab == 'payroll':
        data['directory'] = Payee.objects.order_by('name')
    if tab=='overview':
        data['has_clients'] = bool(data['clients'])
        data['has_opening'] = any(e.kind=='opening' for e in data['entries'])
    if tab=='audit':
        data['log'] = Audit.objects.filter(Q(action__startswith='Finance /') | Q(action__startswith='Generated invoices for subscription') | Q(action__startswith='operations.payment ') | Q(action__startswith='operations.invoice ')).select_related('actor').order_by('-pk')
    return render(request,'finance/panel.html',data)


@finance_view
def create(request, kind, pk=None):
    extra = {}
    args = (request.POST, request.FILES) if request.method == 'POST' else ()
    if kind == 'payee':
        commission = request.GET.get('for') == 'commission'
        tab = 'commissions' if commission else 'payroll'
        title = 'Add employee to payroll'
        form = PayeeForm(request.POST if request.method=='POST' else None, initial={'sales':commission})
    elif kind == 'settle':
        entry = get_object_or_404(Entry, pk=pk, paid=None, status='Approved')
        tab = next(t for t, kinds in ACTIONS.items() if entry.kind in kinds)
        title = f'Record payment of ₹{entry.amount} to {entry.party} / {entry.reference}'
        form = SettlementForm(*args)
    else:
        tab = next((t for t,kinds in ACTIONS.items() if kind in kinds), None)
        if not tab:
            raise Http404
        title = LABELS[kind]
        if kind=='payment':
            form = PaymentForm(*args, initial={'invoice':request.GET.get('invoice')})
            if not form.open_bills:
                extra.update(billing_setup(), no_invoices=True)
        elif kind=='bank':
            form = StatementForm(*args)
        else:
            form = EntryForm(kind,*args)
            if kind == 'commission':
                extra.update(no_sales=not form.has_recipient, no_clients=not form.fields['company'].queryset.exists())
                if extra['no_clients']:
                    extra.update(billing_setup())
            if kind in ('commission','payroll'):
                form.initial['recipient'] = request.GET.get('recipient','')
    if form.is_valid():
        try:
            if kind == 'payee':
                person = services.add_payee(request.user,form.cleaned_data)
                messages.success(request,'Employee added to payroll. No login or invitation was created.')
                destination = 'commission' if commission and person.sales else 'payroll'
                return redirect(f'/workspace/finance/new/{destination}/?recipient=payee:{person.pk}')
            elif kind == 'payment':
                receipt = services.receipt(request.user, form.cleaned_data)
                messages.success(request,'Receipt verified and applied.' if receipt.verified else 'Receipt saved for verification.')
                return redirect(f'/workspace/finance/payments/?client={receipt.invoice.subscription.proposal.company_id}')
            elif kind == 'settle':
                services.transition(request.user,pk,'pay',form.cleaned_data)
            else:
                services.record(request.user,kind,form.cleaned_data)
        except ValidationError as error:
            form.add_error(None,' '.join(error.messages))
        except IntegrityError:
            form.add_error(None,'This reference, conversion or opening balance is already recorded.')
        else:
            messages.success(request,'Record saved.')
            return redirect('finance-tab',tab)
    return render(request,'finance/form.html',dict(layout(tab),form=form,kind=kind,heading=title,**extra))


@finance_view
@require_POST
def action(request, action, pk):
    tab = 'bank'
    try:
        if action in ('verify','reject-receipt'):
            tab = 'payments'
            services.receipt(request.user,pk=pk,reject=action=='reject-receipt')
        elif action == 'generate':
            tab = 'invoices'
            sub = get_object_or_404(Subscription,pk=pk,proposal__company__is_demo=False)
            generate_invoices(sub,request.user)
        elif action == 'match':
            services.reconcile(request.user,pk,request.POST.get('key',''))
        elif action in ('approve','reject','end'):
            tab = 'subscriptions' if action=='end' else 'expenses'
            services.transition(request.user,pk,action,{})
        else:
            raise Http404
    except ValidationError as exc:
        messages.error(request,' '.join(exc.messages))
    except IntegrityError:
        messages.error(request,'That record has already been matched.')
    else:
        messages.success(request,'Finance records updated.')
    return redirect('finance-tab',tab)


@finance_view
@require_GET
def evidence(request, pk):
    proof = get_object_or_404(Evidence,pk=pk)
    response = HttpResponse(bytes(proof.content),content_type='application/octet-stream')
    response['Content-Disposition'] = f'attachment; filename="receipt-{pk}.{proof.extension}"'
    response['X-Content-Type-Options'] = 'nosniff'
    return response


@never_cache
@login_required
@require_GET
def invoice(request, pk):
    user = request.user
    if user.is_superuser:
        services.guard(user)
        company = None
    else:
        profile = getattr(user,'profile',None)
        if not profile or profile.approval_pending or not profile.company_id or profile.company.archived:
            raise PermissionDenied
        company = profile.company
    item = next((i for i in invoices(company,pk) if i.pk==pk), None)
    if not item:
        raise Http404
    response = render(request,'finance/invoice.html',{'i':item})
    if request.GET.get('download'):
        response['Content-Disposition'] = f'attachment; filename="Halcan-INV-{pk}.html"'
    return response


@finance_view
@require_GET
def export(request):
    import subprocess
    from .export import workbook
    try:
        body = workbook(report(month(request)))
    except (OSError,subprocess.SubprocessError):
        messages.error(request,'Excel export unavailable. Check the local Node runtime and Artifact Tool installation.')
        return redirect('finance-tab','reports')
    response = HttpResponse(body,content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="Halcan-Finance.xlsx"'
    return response
