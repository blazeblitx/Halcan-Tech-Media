from decimal import Decimal
from django import forms
from django.utils import timezone
from core.models import Company
from operations.models import Invoice
from .models import Entry, FOUNDERS, Statement, Payee
from .services import recipients, eligible_clients
from .reports import invoices


def date_field(label, **kwargs):
    return forms.DateField(label=label, widget=forms.DateInput(attrs={'type':'date'}, format='%Y-%m-%d'), **kwargs)


class Proof(forms.FileField):
    def clean(self, data, initial=None):
        f = super().clean(data, initial)
        if not f:
            return None
        if f.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Choose a file up to 5 MB.')
        content = f.read()
        for signature, ext in [(b'%PDF-', 'pdf'), (b'\x89PNG\r\n\x1a\n','png'), (b'\xff\xd8\xff','jpg')]:
            if content.startswith(signature):
                return {'content':content, 'extension':ext}
        raise forms.ValidationError('Choose a PDF, PNG or JPEG.')


class PaymentForm(forms.Form):
    invoice = forms.ModelChoiceField(queryset=Invoice.objects.none())
    amount = forms.DecimalField(label='Received (₹)', min_value=Decimal('.01'), max_digits=12, decimal_places=2)
    received = date_field('Received on', initial=timezone.localdate)
    reference = forms.CharField(label='Payment reference', max_length=180)
    proof = Proof(required=False, label='Payment proof (optional, up to 5 MB)')
    verified = forms.BooleanField(required=False, label='I verified this receipt against the bank record')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields['invoice']
        bills = sorted(invoices(), key=lambda i: (i.due, i.pk))
        self.pending = any(i.pending for i in bills)
        self.open_bills = {i.pk:i for i in bills if i.available}
        field.queryset = Invoice.objects.filter(pk__in=self.open_bills)
        field.choices = [('', 'Select an unpaid invoice')] + [
            (i.pk, f'{i.client} · INV-{i.pk} · {i.label} · ₹{i.available:,.2f} available · due {i.due:%d %b %Y}')
            for i in self.open_bills.values()
        ]
        if not self.initial.get('invoice') and len(self.open_bills)==1:
            self.initial['invoice'] = next(iter(self.open_bills))
        field.error_messages.update(required='Choose the invoice for this payment.',
                                    invalid_choice='Select an open invoice. It may already be paid or awaiting verification.')

    def clean(self):
        data = super().clean()
        invoice = data.get('invoice')
        if invoice and data.get('amount') and data['amount'] > self.open_bills[invoice.pk].available:
            self.add_error('amount', f'You can record up to ₹{self.open_bills[invoice.pk].available:,.2f} after pending receipts.')
        return data


class PayeeForm(forms.ModelForm):
    class Meta:
        model = Payee
        fields = ['name','code','sales']
        labels = {'name':'Full name','code':'Unique employee code','sales':'Eligible for sales commissions'}
        help_texts = {'code':'Use the same code every month. This entry does not create a login.'}

    def clean_code(self):
        return self.cleaned_data['code'].upper()


class EntryForm(forms.ModelForm):
    date = date_field('Record date', initial=timezone.localdate)
    recipient = forms.ChoiceField(label='Pay salary to')
    founder = forms.ChoiceField(choices=[('', 'Choose founder')] + [(n,n) for n in FOUNDERS])
    company = forms.ModelChoiceField(queryset=Company.objects.filter(is_demo=False,archived=False), label='Converted client')
    category = forms.ChoiceField(choices=[(x,x) for x in ['Production','Marketing','Travel','Office','Professional fees','Equipment','Other']])
    vendor = forms.CharField(max_length=120, label='Supplier or service')
    renewal = date_field('Next renewal')
    proof = Proof(required=False, label='Receipt (optional, up to 5 MB)')

    class Meta:
        model = Entry
        fields = ['date','reference','amount','credit','notes']
        labels = {'amount':'Total including GST (₹)', 'reference':'Unique record reference', 'notes':'Notes (optional)'}

    def __init__(self, kind, *args, **kwargs):
        # Accept already-open forms from the previous release without trusting their IDs.
        if kind in ('commission','payroll') and args and args[0] is not None:
            data = args[0].copy()
            selected = [f'{k}:{data[k]}' for k in ('founder','staff') if data.get(k)]
            if selected:
                data['recipient'] = selected[0] if len(selected)==1 and not data.get('recipient') else ''
            args = (data,*args[1:])
        super().__init__(*args, **kwargs)
        self.kind = kind
        extras = {'expense':['category','vendor','credit'], 'subscription':['vendor','credit','renewal'],
                  'commission':['recipient','company'], 'payroll':['recipient'],
                  'capital':['founder'], 'loan':['founder'], 'repayment':['founder']}.get(kind, [])
        for name in ('recipient','company','category','vendor','founder','renewal','credit'):
            if name not in extras:
                del self.fields[name]
        if 'recipient' in extras:
            groups = recipients(kind)
            self.has_recipient = bool(groups)
            self.fields['recipient'].choices = [('', 'Choose a recipient')] + groups
            if kind == 'payroll':
                self.fields['date'].label = 'Salary date'
                self.fields['date'].help_text = 'Choose a date in the salary month. Record the actual payment date after saving.'
        if kind == 'commission':
            self.fields['recipient'].label = 'Salesperson'
            self.fields['company'].queryset = eligible_clients(timezone.localdate())
            del self.fields['amount']
        elif 'credit' not in extras:
            self.fields['amount'].label = 'Amount (₹)'
        if 'credit' in extras:
            self.fields['credit'].required = False
            self.fields['credit'].help_text = 'Leave blank for zero input credit.'
        self.order_fields(['date','reference',*extras,'amount','notes','proof'])

    def clean_credit(self):
        return self.cleaned_data['credit'] or Decimal('0.00')

    def clean(self):
        data = super().clean()
        if data.get('renewal') and data.get('date') and data['renewal'] <= data['date']:
            self.add_error('renewal','Renewal must follow the charge.')
        if (data.get('credit') or 0) > (data.get('amount') or 0):
            self.add_error('credit', 'Credit exceeds the total.')
        return data


class StatementForm(forms.ModelForm):
    date = date_field('Statement date', initial=timezone.localdate)

    class Meta:
        model = Statement
        fields = ['date','reference','amount']
        labels = {'reference':'Unique bank reference','amount':'Signed amount (₹, negative for debits)'}

    def clean_amount(self):
        if not self.cleaned_data['amount']:
            raise forms.ValidationError('Enter a non-zero amount.')
        return self.cleaned_data['amount']


class SettlementForm(forms.Form):
    paid = date_field('Paid on', initial=timezone.localdate)
    proof = Proof(required=False, label='Receipt (optional)')
