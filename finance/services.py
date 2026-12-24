"""All finance writes run under the same authorization and transaction boundaries."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from core.access import require_admin
from core.models import Audit, Company
from operations.models import Invoice, Payment
from .models import COMMISSION, COSTS, Entry, Evidence, Statement, Payee, FOUNDERS


def guard(user):
    require_admin(user)
    profile = getattr(user, 'profile', None)
    if profile and (profile.approval_pending or profile.company_id):
        raise PermissionDenied


def audit(user, message):
    Audit.objects.create(actor=user, action='Finance / ' + message)


def check_date(value):
    if value > timezone.localdate():
        raise ValidationError('Choose today or an earlier date for a recorded transaction.')


def attach(proof, **kwargs):
    if proof:
        if Evidence.objects.filter(**kwargs).exists():
            raise ValidationError('A receipt is already attached. Leave the file field empty.')
        Evidence.objects.create(**kwargs, **proof)


def staff_accounts(sales_only=False):
    accounts = User.objects.filter(
        is_active=True, profile__company=None, profile__approval_pending=False,
    ).exclude(username__in=['admin@example.test','sales@example.test','editor@example.test',
                             'client@example.test','other@example.test'])
    if sales_only:
        return accounts.filter(profile__sales=True)
    return accounts.filter(Q(profile__sales=True) | Q(profile__delivery=True) | Q(is_superuser=True))


def recipients(kind):
    sales = kind == 'commission'
    employees = Payee.objects.all()
    if sales:
        employees = employees.filter(sales=True)
    groups = {}
    if not sales:
        groups['Founders'] = [(f'founder:{name}',name) for name in FOUNDERS]
    groups['Portal staff'] = [(f'staff:{u.pk}', str(u)) for u in staff_accounts(sales).order_by('username')]
    groups['Payroll directory'] = [(f'payee:{p.pk}',str(p)) for p in employees.order_by('name','code')]
    return [(group, choices) for group, choices in groups.items() if choices]


def eligible_clients(when):
    """Use the same conversion rules in the selector and at posting time."""
    from operations.models import Subscription
    from django.db.models import Prefetch
    subs = Subscription.objects.filter(
        active=True, proposal__accepted_at__isnull=False,
        proposal__company__is_demo=False, proposal__company__archived=False,
    ).exclude(proposal__company_id__in=Entry.objects.filter(kind='commission').values('company_id'))
    required = Invoice.objects.filter(required_before_work=True).prefetch_related('payments')
    eligible = set()
    for sub in subs.select_related('proposal').prefetch_related(Prefetch('invoice_set',queryset=required,to_attr='advances')):
        if sub.advances and all(
            i.amount > 0 and sum(p.amount for p in i.payments.all() if p.verified and p.received <= when) >= i.amount
            for i in sub.advances
        ):
            eligible.add(sub.proposal.company_id)
    return Company.objects.filter(pk__in=eligible).order_by('name')


@transaction.atomic
def add_payee(user, data):
    guard(user)
    person = Payee(**data)
    person.code = person.code.strip().upper()
    person.full_clean()
    person.save()
    audit(user, f'Added payroll directory entry #{person.pk}')
    return person


@transaction.atomic
def receipt(user, data=None, pk=None, reject=False):
    guard(user)
    if pk:
        p = get_object_or_404(Payment.objects.select_for_update(), pk=pk)
        if p.verified or p.rejected:
            raise ValidationError('This receipt has already been reviewed.')
    else:
        data = data.copy()
        proof = data.pop('proof', None)
        p = Payment(**data)
    i = get_object_or_404(Invoice.objects.select_for_update(), pk=p.invoice_id,
                          subscription__proposal__company__is_demo=False)
    if pk and reject:
        p.rejected = True
        p.save(update_fields=['rejected'])
        audit(user, f'Rejected pending receipt #{p.pk} for invoice {i.pk}, ₹{p.amount}')
        return
    check_date(p.received)
    p.reference = p.reference.strip()
    if not p.reference:
        raise ValidationError('Enter a payment reference.')
    # Pending amounts reserve space for review but never count as cash.
    pending = sum(x.amount for x in i.payments.filter(verified=False,rejected=False).exclude(pk=p.pk))
    if p.amount <= 0 or p.amount > i.outstanding - pending:
        raise ValidationError('Amount exceeds the unpaid balance after pending receipts, or is not positive.')
    if Payment.objects.filter(reference__iexact=p.reference,rejected=False).exclude(pk=p.pk).exists():
        raise ValidationError('Payment reference already recorded.')
    if pk or p.verified:
        p.verified, p.verified_by = True, user
    p.save()
    if not pk:
        attach(proof, payment=p)
    audit(user, f'{"Verified" if p.verified else "Logged"} payment {p.pk} for invoice {i.pk}, ₹{p.amount}')
    return p


def check_funds(entry):
    if entry.kind == 'repayment':
        records = Entry.objects.filter(founder=entry.founder, kind__in=['loan','repayment'])
        incoming = 'loan'
    elif entry.kind == 'release':
        records = Entry.objects.filter(kind__in=['reserve','release'])
        incoming = 'reserve'
    else:
        return
    balance = 0
    for item in records.select_for_update().order_by('date','pk'):
        balance += item.amount if item.kind == incoming else -item.amount
        if balance < 0:
            raise ValidationError('Insufficient recorded funds on this date.')


@transaction.atomic
def record(user, kind, data):
    guard(user)
    data = data.copy()
    proof = data.pop('proof', None)
    if kind == 'bank':
        check_date(data['date'])
        data['reference'] = data['reference'].upper()
        if Statement.objects.filter(reference__iexact=data['reference']).exists():
            raise ValidationError('Bank reference already recorded.')
        line = Statement.objects.create(**data)
        audit(user, f'Added bank line {line.pk} for ₹{line.amount}')
        return
    check_date(data['date'])
    data['reference'] = data['reference'].upper()
    if kind == 'reserve':
        from .reports import report, month_start
        ledger = report(month_start(timezone.localdate()))
        through = data['date']
        cash = sum(row['amount'] for row in ledger['cash'] if row['date'] <= through)
        for e in ledger['entries']:
            if e.date <= through and e.status == 'Approved':
                if e.kind in ('opening','release'):
                    cash += e.amount
                elif e.kind == 'reserve':
                    cash -= e.amount
        if data['amount'] > min(cash, ledger['total']['available']):
            raise ValidationError('This allocation exceeds unreserved book cash. Check opening cash and verified receipts.')
    if kind in ('payroll', 'commission'):
        target = data.pop('recipient')
        role, _, value = target.partition(':')
        if role == 'founder' and kind == 'payroll' and value in FOUNDERS:
            data['founder'] = value
        elif role == 'staff':
            data['staff'] = get_object_or_404(staff_accounts(kind=='commission').select_for_update(),pk=value)
        elif role == 'payee':
            people = Payee.objects.select_for_update()
            if kind == 'commission':
                people = people.filter(sales=True)
            data['payee'] = get_object_or_404(people,pk=value)
        else:
            raise ValidationError('Choose an eligible recipient.')
    if kind == 'commission':
        c = get_object_or_404(Company.objects.select_for_update(), pk=data['company'].pk, archived=False, is_demo=False)
        if not eligible_clients(data['date']).filter(pk=c.pk).exists():
            raise ValidationError('Select an uncredited conversion with a verified advance on the commission date.')
        data['amount'] = COMMISSION
    if kind == 'payroll':
        if Entry.objects.filter(kind=kind, staff=data.get('staff'), payee=data.get('payee'), founder=data.get('founder',''),
                                date__year=data['date'].year, date__month=data['date'].month).exists():
            raise ValidationError('Salary already recorded for this payee and month.')
    if kind == 'subscription':
        previous = Entry.objects.filter(kind=kind,vendor__iexact=data['vendor'],ended=False,date__lte=data['date'])
        for old in previous.select_for_update():
            old.ended = True
            old.save(update_fields=['ended'])
            audit(user, f'Closed renewal reminder #{old.pk} after a new charge')
        data['ended'] = Entry.objects.filter(kind=kind,vendor__iexact=data['vendor'],date__gt=data['date']).exists()
    entry = Entry.objects.create(kind=kind, actor=user, status='Pending' if kind=='expense' else 'Approved',
                                 paid=None if kind in COSTS else data['date'], **data)
    check_funds(entry)
    attach(proof, entry=entry)
    audit(user, f'Recorded {kind} #{entry.pk} for ₹{entry.amount} ({entry.status})')


@transaction.atomic
def transition(user, pk, action, data):
    guard(user)
    entry = get_object_or_404(Entry.objects.select_for_update(), pk=pk)
    if action in ('approve','reject') and entry.kind == 'expense' and entry.status == 'Pending':
        entry.status = 'Approved' if action == 'approve' else 'Rejected'
    elif action == 'pay' and entry.kind in COSTS and entry.status == 'Approved' and not entry.paid:
        check_date(data['paid'])
        if data['paid'] < entry.date:
            raise ValidationError('Payment cannot precede the record date.')
        entry.paid = data['paid']
        attach(data.get('proof'), settlement=entry)
    elif action == 'end' and entry.kind == 'subscription' and not entry.ended:
        entry.ended = True
    else:
        raise ValidationError('This action is no longer available.')
    entry.save()
    audit(user, f'{action} {entry.kind} #{pk} for ₹{entry.amount}, paid {entry.paid or "—"}')


@transaction.atomic
def reconcile(user, pk, key):
    guard(user)
    line = get_object_or_404(Statement.objects.select_for_update(), pk=pk)
    previous = (line.entry_id, line.payment_id)
    if key == 'unlink':
        line.entry = line.payment = None
    else:
        if any(previous) or not key[1:].isdecimal() or len(key)>19:
            raise ValidationError('Choose an unmatched record.')
        if key.startswith('P'):
            line.payment = get_object_or_404(Payment.objects.select_for_update(), pk=int(key[1:]),
                verified=True, invoice__subscription__proposal__company__is_demo=False)
            amount = line.payment.amount
        elif key.startswith('E'):
            line.entry = get_object_or_404(Entry.objects.select_for_update(), pk=int(key[1:]))
            amount = line.entry.cash
        else:
            raise ValidationError('Choose a cash record.')
        if amount != line.amount or not amount:
            raise ValidationError('Amounts and directions must match.')
    line.save()
    audit(user, f'Bank line {pk}, previous entry/payment {previous}, action {key}')
