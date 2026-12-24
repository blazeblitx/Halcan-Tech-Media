from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

FOUNDERS = {'Eshwar': 40, 'Charan': 30, 'Karthik': 30}
COMMISSION = Decimal('1250.00')
RESERVE = Decimal('0.10')
COSTS = ('expense', 'payroll', 'commission', 'subscription')
KINDS = {
    'capital': 'Capital contribution', 'loan': 'Founder loan received',
    'repayment': 'Principal repaid', 'expense': 'Expense', 'payroll': 'Salary',
    'commission': 'Commission', 'subscription': 'Subscription charge',
    'gst': 'GST remittance', 'reserve': 'Set aside', 'release': 'Release reserve',
    'opening': 'Opening cash',
}


class Payee(models.Model):
    """Payroll directory entries grant no login or application permissions."""
    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=120)
    sales = models.BooleanField(default=False)

    def __str__(self):
        return f'{self.name} · {self.code}'


class Entry(models.Model):
    payee = models.ForeignKey(Payee, null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=15, choices=KINDS)
    date = models.DateField(default=timezone.localdate)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal('.01'))])
    credit = models.DecimalField('Eligible input GST included (₹)', max_digits=14, decimal_places=2,
                                 default=0, validators=[MinValueValidator(0)])
    founder = models.CharField(max_length=12, choices={x: x for x in FOUNDERS}, blank=True)
    staff = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name='earnings')
    company = models.ForeignKey('core.Company', null=True, on_delete=models.PROTECT)
    category = models.CharField(max_length=40, blank=True)
    vendor = models.CharField(max_length=120, blank=True)
    renewal = models.DateField(null=True)
    ended = models.BooleanField(default=False)
    reference = models.CharField(max_length=120, unique=True)
    notes = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices={s:s for s in ('Pending','Approved','Rejected')})
    paid = models.DateField(null=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-pk']
        constraints = [
            *[
                models.UniqueConstraint(
                    models.F(field), models.functions.TruncMonth('date'),
                    condition=models.Q(kind='payroll', **condition),
                    name=f'one_salary_per_month_{field}',
                )
                for field, condition in (
                    ('staff', {'staff__isnull': False}),
                    ('payee', {'payee__isnull': False}),
                    ('founder', {'founder__gt': ''}),
                )
            ],
            models.UniqueConstraint(fields=['company'], condition=models.Q(kind='commission'), name='one_conversion_per_client'),
            models.UniqueConstraint(fields=['kind'], condition=models.Q(kind='opening'), name='single_opening_cash'),
            models.CheckConstraint(condition=models.Q(amount__gt=0, credit__gte=0, credit__lte=models.F('amount')), name='finance_valid_amount'),
        ]

    @property
    def party(self):
        return self.founder or self.vendor or str(self.payee or self.staff or self.get_kind_display())

    @property
    def cash(self):
        if not self.paid or self.status != 'Approved' or self.kind in ('reserve', 'release', 'opening'):
            return Decimal('0')
        return self.amount if self.kind in ('capital','loan') else -self.amount


class Statement(models.Model):
    date = models.DateField()
    reference = models.CharField(max_length=120, unique=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    entry = models.OneToOneField(Entry, null=True, on_delete=models.PROTECT)
    payment = models.OneToOneField('operations.Payment', null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(entry=None) | models.Q(payment=None), name='single_bank_source')]


class Evidence(models.Model):
    settlement = models.OneToOneField(Entry, related_name='settlement_proof', null=True, on_delete=models.PROTECT)
    entry = models.OneToOneField(Entry, null=True, on_delete=models.PROTECT)
    payment = models.OneToOneField('operations.Payment', null=True, on_delete=models.PROTECT)
    content = models.BinaryField()
    extension = models.CharField(max_length=4)
