"""Read models for the role-specific workspace."""
from collections import defaultdict
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.core.paginator import Paginator
from django.utils import timezone

from operations.models import Campaign, CycleQuota, Invoice, QuotaItem
from . import crm
from .clients import active_clients, current_cycles
from .models import Audit, Cycle, Enquiry, Profile


SECTIONS = {
    'overview': 'Overview', 'sales': 'Sales CRM', 'enquiries': 'Enquiries',
    'periods': 'Service periods', 'delivery': 'Delivery', 'billing': 'Billing',
    'campaigns': 'Campaigns', 'activity': 'Activity',
}


def billing_context(request, invoices, today):
    # Aggregate only verified service payments; never campaign spend.
    rows = invoices.annotate(verified_total=Sum('payments__amount', filter=Q(payments__verified=True), default=Decimal('0')))
    summaries = dict(invoiced=Decimal('0'), paid=Decimal('0'), outstanding=Decimal('0'), overdue_total=Decimal('0'))
    overdue_clients = defaultdict(lambda: {'count': 0, 'amount': Decimal('0')})
    records = []
    status = request.GET.get('status', 'all')
    if status not in ('all', 'overdue', 'open', 'paid'):
        status = 'all'
    search = request.GET.get('q', '').strip()[:120]
    for invoice in rows:
        balance = invoice.amount - invoice.verified_total
        late = invoice.due < today and balance > 0
        company = invoice.subscription.proposal.company
        summaries['invoiced'] += invoice.amount
        summaries['paid'] += invoice.verified_total
        summaries['outstanding'] += max(Decimal('0'), balance)
        if late:
            summaries['overdue_total'] += balance
            group = overdue_clients[company.pk]
            group.update(company=company)
            group['count'] += 1
            group['amount'] += balance
        if search and search.casefold() not in f'{company.name} {invoice.label} {invoice.pk}'.casefold():
            continue
        if status == 'overdue' and not late or status == 'open' and balance <= 0 or status == 'paid' and balance > 0:
            continue
        records.append(dict(invoice=invoice, company=company, balance=balance, late=late))
    return dict(**summaries, overdue_clients=sorted(overdue_clients.values(), key=lambda r: (-r['amount'], r['company'].name)),
                overdue_invoices=sum(r['count'] for r in overdue_clients.values()),
                billing_status=status, billing_q=search, billing_rows=Paginator(records, 25).get_page(request.GET.get('page')))


def service_cards(cycles, today):
    metrics = {
        'pending': Count('deliverable', filter=Q(deliverable__status='In Review')),
    }
    for kind in ('Reel', 'Graphic'):
        match = Q(deliverable__kind=kind)
        metrics[kind] = Count('deliverable', filter=match & Q(deliverable__status='Published'))
        metrics[kind + '_edited'] = Count('deliverable', filter=match & Q(deliverable__edits_complete=True))

    for c in cycles.select_related('company', 'subscription__proposal').annotate(**metrics).order_by('-start', '-pk'):
        edits = {'Reel': c.Reel_edited, 'Graphic': c.Graphic_edited}
        used = edits if c.quota_basis == 'edits' else {'Reel': c.Reel, 'Graphic': c.Graphic}
        yield {
            'cycle': c, 'reels': c.Reel, 'graphics': c.Graphic, 'edits': edits,
            'pending': c.pending, 'reels_used': used['Reel'], 'graphics_used': used['Graphic'],
            'reels_left': max(0, c.reels - used['Reel']),
            'graphics_left': max(0, c.graphics - used['Graphic']),
            'period': 'Upcoming' if c.start > today else 'Past' if c.end < today else 'Current',
        }


def context(request, work):
    today = timezone.localdate()
    user, admin = request.user, request.user.is_superuser
    profile = user.profile
    sales = crm.dashboard(request)
    company = profile.company if not admin else None
    cycles = Cycle.objects.filter(company__archived=False)
    invoices = Invoice.objects.select_related('subscription__proposal__company').order_by('-due')
    # The period cards already show the two built-in production quotas.
    quotas = CycleQuota.objects.select_related('cycle__company').exclude(
        category__in=('Reel', 'Graphic'), items__isnull=True,
    )
    service_items = QuotaItem.objects.select_related('quota__cycle__company', 'assignee')
    campaigns = Campaign.objects.select_related('company')
    enquiries = Enquiry.objects.select_related('assigned_to', 'selected_package', 'company', 'proposal').order_by('-created')
    extra = {}
    if admin:
        extra.update(
            active_count=active_clients(today).count(),
            package_totals=current_cycles(today).values('plan').annotate(count=Count('company', distinct=True)).order_by('-count', 'plan'),
            approvals=Profile.objects.filter(user__is_active=False, approval_pending=True).count(),
            new=enquiries.filter(status='New').count(),
            selections=enquiries.filter(selected_package__isnull=False).values('selected_package__name').annotate(count=Count('pk')).order_by('-count', 'selected_package__name'),
            **billing_context(request, invoices.filter(subscription__proposal__company__is_demo=False), today),
            audits=Audit.objects.select_related('actor').order_by('-created')[:30],
        )
    elif company:
        cycles = cycles.filter(company=company)
        invoices = invoices.filter(subscription__proposal__company=company)
        quotas = quotas.filter(cycle__company=company)
        service_items = service_items.filter(quota__cycle__company=company)
        campaigns = campaigns.filter(company=company)
        enquiries = enquiries.filter(company=company)
    else:
        cycles, invoices = cycles.none(), invoices.none()
        quotas = quotas.filter(items__assignee=user).distinct() if profile.delivery else quotas.none()
        service_items = service_items.filter(assignee=user) if profile.delivery else service_items.none()
        campaigns = campaigns.filter(manager=user) if profile.delivery else campaigns.none()
        enquiries = enquiries.filter(assigned_to=user) if sales else enquiries.none()

    enquiry_stage = request.GET.get('status', '')
    enquiry_search = request.GET.get('q', '').strip()[:120]
    filtered_enquiries = enquiries
    if enquiry_stage in crm.STAGES:
        filtered_enquiries = filtered_enquiries.filter(status=enquiry_stage)
    if enquiry_search:
        filtered_enquiries = filtered_enquiries.filter(Q(name__icontains=enquiry_search) | Q(business__icontains=enquiry_search) | Q(email__icontains=enquiry_search))
    extra.update(enquiry_rows=Paginator(filtered_enquiries, 20).get_page(request.GET.get('page')),
                 enquiry_stage=enquiry_stage, enquiry_search=enquiry_search, enquiry_stages=crm.STAGES)
    period = request.GET.get('cycle', '')
    if period.isdecimal() and len(period) < 19:
        cycles = cycles.filter(pk=period)
        work = work.filter(cycle_id=period)
        quotas = quotas.filter(cycle_id=period)
        service_items = service_items.filter(quota__cycle_id=period)
    pending = work.filter(status='In Review')
    overdue = work.filter(due__lt=today).exclude(status='Published')
    items = {'overdue': overdue, 'approval': pending}.get(request.GET.get('filter'), work)
    return dict(
        today=today, cards=list(service_cards(cycles, today)), crm=sales,
        items=items.select_related('cycle__company', 'assignee').order_by('due', 'pk'),
        overdue=overdue.count(), pending=pending.count(), company=company,
        followups=sales['due'] if sales else 0, enquiries=enquiries,
        invoices=invoices, campaigns=campaigns, quotas=quotas, service_items=service_items, **extra,
    )
