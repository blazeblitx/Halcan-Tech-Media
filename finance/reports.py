from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from django.db.models import Prefetch
from core.models import Company
from operations.models import Invoice, Payment
from .models import COSTS, FOUNDERS, RESERVE, Entry, Statement

ZERO = Decimal('0.00')


def cents(value):
    return value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def invoices(company=None,pk=None):
    rows = Invoice.objects.filter(subscription__proposal__company__is_demo=False).select_related(
        'subscription__proposal__company').prefetch_related(Prefetch('payments',queryset=Payment.objects.select_related(
            'evidence','statement','verified_by').defer('evidence__content').order_by('received','pk'))).order_by('pk')
    if company:
        rows = rows.filter(subscription__proposal__company=company)
    if pk:
        rows = rows.filter(subscription__invoice__pk=pk)
    groups = defaultdict(list)
    for i in rows:
        groups[i.subscription_id].append(i)
    for group in groups.values():
        contract = group[0].subscription.proposal.contract_snapshot
        rate = Decimal(str(contract.get('tax_percent',0)))
        price = Decimal(str(contract.get('price',0)))
        gross = sum(i.amount for i in group)
        # Historical schedules used half-even. Reconcile both conventions to the signed net price.
        exact = price*(1+rate/100)
        complete = contract and gross in (cents(exact), exact.quantize(Decimal('0.01')))
        remaining = price
        for i in group:
            i.issued = timezone.localdate(i.created)
            i.client = i.subscription.proposal.company
            i.net = cents(i.amount/(1+rate/100))
            if complete:
                gross -= i.amount
                # Remaining net must fit in the remaining instalments even for tiny amounts.
                i.net = min(i.amount, remaining, max(i.net, remaining-gross))
                remaining -= i.net
            i.tax = i.amount - i.net
            i.history = list(i.payments.all())
            i.confirmed = sum((p.amount for p in i.history if p.verified), ZERO)
            i.balance = max(ZERO, i.amount-i.confirmed)
            i.pending = sum((p.amount for p in i.history if not p.verified and not p.rejected), ZERO)
            i.available = max(ZERO, i.balance - i.pending)
            yield i


def month_start(d, delta=0):
    y, m = divmod(d.year*12 + d.month-1+delta,12)
    return date(y,m+1,1)


def report(end):
    today = timezone.localdate()
    months = {month_start(end,k):defaultdict(Decimal, month=month_start(end,k)) for k in range(-11,1)}
    totals = defaultdict(Decimal)
    clients = {c.pk:defaultdict(Decimal, company=c) for c in Company.objects.filter(is_demo=False).order_by('name')}
    founders = {n:defaultdict(Decimal, name=n, share=share) for n,share in FOUNDERS.items()}
    entries = list(Entry.objects.select_related('staff','company','payee','evidence','settlement_proof','statement').defer('evidence__content','settlement_proof__content'))
    bills, payments, cash, reminders = [], [], [], []
    def add(d,key,value):
        totals[key] += value
        m = months.get(month_start(d))
        if m is not None:
            m[key] += value

    def flow(key, obj, when, amount):
        add(when,'inflow' if amount>0 else 'outflow',abs(amount))
        cash.append(dict(key=key, date=when, reference=obj.reference, amount=amount,
                         matched=hasattr(obj,'statement')))

    for i in invoices():
        bills.append(i)
        c = clients[i.client.pk]
        add(i.issued,'revenue',i.net)
        add(i.issued,'output',i.tax)
        c['billed'] += i.amount
        c['received'] += i.confirmed
        c['balance'] += i.balance
        totals['outstanding'] += i.balance
        i.late = i.balance and i.due < today
        if i.late:
            c['late'] += i.balance
            totals['late'] += i.balance
        if i.balance and i.due <= today + timedelta(days=7):
            reminders.append(i)
        for p in i.history:
            p.invoice = i
            payments.append(p)
            if not p.verified and not p.rejected:
                totals['pending'] += p.amount
            if p.verified:
                add(p.received,'collected',p.amount)
                flow(f'P{p.pk}',p,p.received,p.amount)
    for e in entries:
        if e.status != 'Approved':
            continue
        if e.kind in COSTS:
            add(e.date,e.kind,e.amount-e.credit)
            add(e.date,'cost',e.amount-e.credit)
            add(e.date,'input',e.credit)
            if not e.paid:
                totals['payables'] += e.amount
        else:
            add(e.date,e.kind,e.amount)
        if e.kind in ('capital','loan','repayment'):
            founders[e.founder][e.kind] += e.amount
        if e.cash:
            flow(f'E{e.pk}',e,e.paid,e.cash)
    for f in founders.values():
        f['debt'] = f['loan']-f['repayment']
        f['capital'] += ZERO
    fields = 'pending revenue cost input output gst expense payroll commission subscription collected inflow outflow opening reserve release late outstanding payables capital loan repayment'
    for row in [totals,*months.values()]:
        for k in fields.split():
            row[k] += ZERO
        row['profit'] = row['revenue'] - row['cost']
        row['movement'] = row['inflow']-row['outflow']
        row['liability'] = row['output']-row['input']-row['gst']
        row['target'] = cents(row['revenue']*RESERVE)
        row['held'] = row['reserve']-row['release']
    totals['cash'] = totals['opening']+totals['movement']
    totals['available'] = totals['cash']-totals['held']
    totals['gap'] = max(ZERO,totals['target']-totals['held'])
    for c in clients.values():
        for k in ('received','billed','balance','late'):
            c[k] += ZERO
    peak = max([max(m['revenue'],m['cost']) for m in months.values()] + [1])
    for m in months.values():
        m['sales_bar'] = int(m['revenue']*100/peak)
        m['cost_bar'] = int(m['cost']*100/peak)
    bank = list(Statement.objects.select_related('payment','entry').order_by('-date','-pk'))
    for line in bank:
        line.options = [r for r in cash if not r['matched'] and r['amount']==line.amount]
        line.source = line.payment or line.entry
        if line.source:
            line.valid = line.amount == (line.entry.cash if line.entry_id else line.payment.amount if line.payment.verified else None)
    totals['bank'] = totals['opening'] + sum(s.amount for s in bank)
    totals['difference'] = totals['cash']-totals['bank']
    return dict(today=today, end=end, months=list(months.values()), total=dict(totals),
                current=months[end], founders=list(founders.values()), clients=list(clients.values()),
                bills=sorted(bills,key=lambda i:i.due), receipts=sorted(payments,key=lambda p:p.received,reverse=True),
                reminders=sorted(reminders,key=lambda i:i.due), entries=entries, bank=bank, cash=cash,
                renewals=[e for e in entries if e.renewal and not e.ended and e.renewal<=today+timedelta(days=7)],
                unmatched=[r for r in cash if not r['matched']])
