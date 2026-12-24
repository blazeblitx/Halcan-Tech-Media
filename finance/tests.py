from datetime import timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from core.models import Audit, Company, Profile
from operations.models import Invoice, Package, Payment, Proposal, Subscription
from operations.services import activate, generate_invoices
from .models import Entry, Statement
from .reports import month_start, report
from .views import TABS


class FinanceTests(TestCase):
    base = '/workspace/finance/'

    @classmethod
    def setUpTestData(cls):
        call_command('seed_official',verbosity=0)
        cls.admin = User.objects.create_superuser('finance-test')
        cls.rep = User.objects.create_user('rep-test')
        cls.client_user = User.objects.create_user('client-test')
        cls.company = Company.objects.create(name='Test only',contact='client@example.test')
        Profile.objects.create(user=cls.admin)
        Profile.objects.create(user=cls.rep,sales=True)
        Profile.objects.create(user=cls.client_user,company=cls.company)
        cls.today = timezone.localdate()
        v = Package.objects.get(name='Growth').current
        v.tax_percent=18
        v.save()
        proposal = Proposal.objects.create(company=cls.company,version=v,owner=cls.admin,
            negotiated_price=v.price,terms=v.terms,scope='Test',accepted_at=timezone.now())
        cls.sub = Subscription.objects.create(proposal=proposal,start=cls.today-timedelta(days=20),
                                               end=cls.today+timedelta(days=10))
        generate_invoices(cls.sub,cls.admin)
        cls.i = cls.sub.invoice_set.get(required_before_work=True)

    def setUp(self):
        self.client.force_login(self.admin)

    def post(self,kind,ref,amount=100,**extra):
        return self.client.post(self.base+'new/'+kind+'/',dict(
            date=self.today,amount=amount,reference=ref,**extra))

    def action(self,kind,obj,**extra):
        return self.client.post(f'{self.base}action/{kind}/{obj.pk}/',extra)

    def totals(self):
        return report(month_start(self.today))['total']

    def test_pages_and_scopes(self):
        for tab in TABS:
            self.assertEqual(self.client.get(self.base+tab+'/').status_code,200)
        self.assertContains(self.client.get('/workspace/'),self.base)
        for u in [self.rep,self.client_user]:
            self.client.force_login(u)
            for path in ['', 'reports/', 'export.xlsx', 'proof/1/', 'new/payroll/']:
                self.assertEqual(self.client.get(self.base+path).status_code,403)
            self.assertEqual(self.post('capital','inject',founder='Charan').status_code,403)
        self.assertFalse(Entry.objects.exists())
        self.assertContains(self.client.get(f'{self.base}invoice/{self.i.pk}/'),'20237.00')
        other = Company.objects.create(name='Second',contact='other@example.test')
        Profile.objects.filter(user=self.client_user).update(company=other)
        self.assertEqual(self.client.get(f'{self.base}invoice/{self.i.pk}/').status_code,404)

    def test_payment_gate_commission_and_quota(self):
        self.assertEqual(self.i.amount,Decimal('20237.00'))
        self.assertEqual(self.sub.invoice_set.get(required_before_work=False).due,self.sub.start+timedelta(days=15))
        self.assertEqual(self.totals()['output'],4410)
        self.assertEqual(self.totals()['revenue'],24500)
        pay=dict(invoice=self.i.pk,received=self.today)
        self.assertEqual(self.post('payment','R1',1000,proof=SimpleUploadedFile('proof.pdf',b'%PDF-1.7'),**pay).status_code,302)
        p=Payment.objects.get()
        self.assertEqual(self.totals()['cash'],0)
        self.assertEqual(self.totals()['late'],28910)
        self.assertEqual(self.client.get(self.base+'proof/'+str(p.evidence.pk)+'/').content,b'%PDF-1.7')
        self.action('verify',p)
        self.assertEqual(self.totals()['late'],27910)
        self.post('payment','R2',20000,verified='on',**pay)
        self.assertEqual(Payment.objects.count(),1)
        commission=dict(staff=self.rep.pk,company=self.company.pk)
        self.post('commission','C0',**commission)
        self.assertFalse(Entry.objects.exists())
        self.post('payment','R3',19237,verified='on',**pay)
        active = activate(self.sub,self.admin)
        self.assertEqual(active.cycle.reels,15)
        self.assertEqual(self.post('commission','C1',1,**commission).status_code,302)
        self.post('commission','C2',1,**commission)
        self.assertEqual(Entry.objects.get().amount,1250)
        self.assertEqual(self.totals()['profit'],23250)
        self.assertEqual(self.totals()['cash'],20237)
        self.client.force_login(self.rep)
        self.assertContains(self.client.get('/workspace/'),'1250')
        self.assertEqual(self.client.get(self.base+'proof/'+str(p.evidence.pk)+'/').status_code,403)

    def test_approval_cash_and_bank(self):
        self.post('expense','SUP',118,category='Office',vendor='Paper',credit=18)
        e=Entry.objects.get()
        self.assertEqual(self.totals()['cost'],0)
        self.assertEqual(self.client.post(f'{self.base}settle/{e.pk}/',{'paid':self.today}).status_code,404)
        self.action('approve',e)
        self.assertEqual(self.totals()['input'],18)
        self.assertEqual(self.totals()['cost'],100)
        self.assertEqual(self.totals()['cash'],0)
        self.client.post(f'{self.base}settle/{e.pk}/',{'paid':self.today})
        self.assertEqual(self.totals()['cash'],-118)
        self.post('bank','B1',118)
        b=Statement.objects.get()
        self.action('match',b,key=f'E{e.pk}')
        b.refresh_from_db()
        self.assertIsNone(b.entry_id)
        self.post('bank','B2',-118)
        b=Statement.objects.get(reference='B2')
        self.action('match',b,key=f'E{e.pk}')
        b.refresh_from_db()
        self.assertEqual(b.entry_id,e.pk)
        self.assertContains(self.client.get(self.base+'bank/'),'Matched to SUP')
        self.action('match',b,key='unlink')
        self.assertTrue(Audit.objects.filter(actor=self.admin,action__contains='unlink').exists())

    def test_financing_and_reserve_are_separate(self):
        self.post('capital','C',1000,founder='Charan')
        self.post('loan','L',500,founder='Eshwar')
        self.post('repayment','R',501,founder='Eshwar')
        self.assertEqual(Entry.objects.count(),2)
        self.post('repayment','R2',200,founder='Eshwar')
        self.post('reserve','H',400)
        self.post('release','U',600)
        self.post('opening','O',300)
        self.post('opening','O2',300)
        t=self.totals()
        self.assertEqual((t['cash'],t['available'],t['target'],t['profit']),(1600,1200,2450,24500))
        self.company.is_demo=True
        self.company.save()
        self.assertEqual(self.totals()['revenue'],0)
        self.assertNotContains(self.client.get(self.base+'payments/'),'Test only')

    def test_payroll_and_subscription(self):
        self.post('payroll','S',5000,founder='Karthik')
        self.post('payroll','S2',5000,founder='Karthik')
        self.post('payroll','S3',1000,staff=self.client_user.pk)
        self.post('subscription','A',150,credit=0,vendor='Editing',renewal=self.today+timedelta(days=3))
        self.assertEqual(self.totals()['payables'],5150)
        self.assertContains(self.client.get(self.base),'Editing renewal')
        self.assertEqual(self.totals()['cash'],0)

    def test_clean_form_get_and_invoice_selection(self):
        from .views import LABELS
        for kind in [*LABELS, 'payee']:
            with self.subTest(kind=kind):
                response = self.client.get(f'{self.base}new/{kind}/')
                self.assertFalse(response.context['form'].is_bound)
                self.assertNotContains(response,'This field is required')
        selected = self.client.get(f'{self.base}new/payment/?invoice={self.i.pk}')
        self.assertContains(selected,f'value="{self.i.pk}" selected')
        self.assertContains(selected,'20,237.00')
        self.assertContains(selected,f'value="{self.today.isoformat()}"')
        self.assertContains(self.client.get(self.base+'new/payroll/'),'founder:Charan')

    def test_first_run_setup_and_signed_billing_path(self):
        self.company.is_demo=True
        self.company.save()
        empty=self.client.get(self.base+'new/payment/')
        self.assertContains(empty,'No open invoices')
        self.assertNotContains(empty,'name="invoice"')
        self.assertContains(empty,'/clients/new/')
        self.assertNotContains(empty,self.company.name)
        self.post('payment','fake',100,invoice=self.i.pk,received=self.today)
        self.assertFalse(Payment.objects.exists())
        create = self.client.post('/clients/new/',dict(name='Isolated fixture',contact='billing@example.test',
                                                       package=self.sub.proposal.version_id))
        self.assertEqual(create.status_code,302)
        self.assertContains(self.client.get(self.base+'new/payment/'),create.url)
        self.client.post(create.url,dict(step='schedule',start=self.today,end=self.today+timedelta(days=29)))
        self.assertFalse(Invoice.objects.filter(subscription__proposal__company__is_demo=False).exists())
        self.client.post(create.url,dict(step='schedule',start=self.today,
                                         end=self.today+timedelta(days=29),confirmed='on'))
        real=Invoice.objects.filter(subscription__proposal__company__is_demo=False)
        self.assertEqual(real.count(),2)
        first=real.get(required_before_work=True)
        self.assertContains(self.client.get(create.url),f'{self.base}new/payment/?invoice={first.pk}')
        self.assertContains(self.client.get(self.base+'new/payment/'),'Isolated fixture')
        self.assertEqual(real.get(required_before_work=False).due,self.today+timedelta(days=15))

    def test_pending_review_rejection_and_overpayment(self):
        pay=dict(invoice=self.i.pk,received=self.today)
        self.post('payment','R-100',self.i.amount,**pay)
        row=Payment.objects.get()
        self.assertNotContains(self.client.get(self.base+'new/payment/'),f'INV-{self.i.pk} ·')
        self.assertEqual(self.totals()['pending'],self.i.amount)
        self.post('payment','R-101',1,verified='on',**pay)
        self.assertEqual(Payment.objects.count(),1)
        self.assertEqual(self.totals()['cash'],0)
        self.action('reject-receipt',row)
        self.action('verify',row)
        row.refresh_from_db()
        self.assertTrue(row.rejected)
        self.assertFalse(row.verified)
        self.assertContains(self.client.get(self.base+'payments/'),'Rejected')
        self.post('payment','R-100',500,verified='on',**pay)
        self.post('payment','r-100',500,verified='on',**pay)
        self.assertEqual(self.totals()['cash'],500)
        self.post('payment','R-102',self.i.amount-499,**pay)
        self.assertEqual(Payment.objects.count(),2)
        self.assertEqual(self.totals()['pending'],0)
        self.assertEqual(self.totals()['outstanding'],28410)
        self.assertTrue(Audit.objects.filter(action__contains='Rejected pending receipt').exists())

    def test_employee_without_account_and_salary_settlement(self):
        from .models import Payee
        count=User.objects.count()
        add=self.client.post(self.base+'new/payee/',dict(name='Test editor',code='emp-11'))
        self.assertEqual(add.status_code,302)
        person=Payee.objects.get()
        self.assertEqual(User.objects.count(),count)
        self.assertContains(self.client.get(add.url),f'value="payee:{person.pk}" selected')
        self.client.post(self.base+'new/payee/',dict(name='Duplicate',code='Emp-11'))
        self.assertEqual(Payee.objects.count(),1)
        recipient=f'payee:{person.pk}'
        self.post('payroll','W1',1500,recipient=recipient,proof=SimpleUploadedFile('salary.pdf',b'%PDF-1.7'))
        self.post('payroll','W2',1500,recipient=recipient)
        e=Entry.objects.get()
        self.assertEqual(e.payee,person)
        self.assertEqual(self.totals()['payables'],1500)
        url=f'{self.base}settle/{e.pk}/'
        self.assertFalse(self.client.get(url).context['form'].is_bound)
        self.client.post(url,dict(paid=self.today,proof=SimpleUploadedFile('paid.pdf',b'%PDF-1.5')))
        e.refresh_from_db()
        self.assertEqual(bytes(e.evidence.content),b'%PDF-1.7')
        self.assertEqual(bytes(e.settlement_proof.content),b'%PDF-1.5')
        self.assertEqual(self.totals()['cash'],-1500)
        self.assertEqual(self.totals()['payables'],0)
        self.assertEqual(self.client.post(url,dict(paid=self.today)).status_code,404)
        self.assertContains(self.client.get(self.base+'payroll/'),'EMP-11')

    def test_eligibility_and_cross_role_forgery(self):
        from .models import Payee
        disabled=User.objects.create_user('inactive',is_active=False)
        Profile.objects.create(user=disabled,sales=True)
        for index,user in enumerate([disabled,self.client_user]):
            self.post('payroll',f'bad{index}',recipient=f'staff:{user.pk}')
        self.assertFalse(Entry.objects.exists())
        self.post('payroll','F1',1200,recipient='founder:Charan')
        self.post('payroll','F2',1200,recipient='founder:Charan')
        self.post('payroll','S1',3500,recipient=f'staff:{self.rep.pk}')
        self.assertEqual(Entry.objects.count(),2)
        self.assertEqual(self.totals()['payroll'],4700)
        self.assertContains(self.client.get(self.base+'new/commission/'),'No eligible conversions')
        self.post('payment','conversion',self.i.amount,invoice=self.i.pk,received=self.today,verified='on')
        activate(self.sub,self.admin)
        employee=Payee.objects.create(code='T1',name='Non-sales')
        self.post('commission','bad',recipient=f'payee:{employee.pk}',company=self.company.pk)
        self.assertFalse(Entry.objects.filter(kind='commission').exists())
        employee.sales=True
        employee.save()
        self.post('commission','earned',recipient=f'payee:{employee.pk}',company=self.company.pk)
        self.assertEqual(Entry.objects.get(kind='commission').amount,1250)
        self.assertContains(self.client.get(self.base+'new/commission/'),'No eligible conversions')
        self.client.force_login(self.rep)
        self.assertEqual(self.client.post(self.base+'new/payee/',dict(code='T2',name='Blocked')).status_code,403)
        self.assertEqual(Payee.objects.count(),1)

    def test_controls_for_reserve_gst_and_bank(self):
        self.post('reserve','excess',1)
        self.assertFalse(Entry.objects.exists())
        self.post('capital','fund',500,founder='Eshwar')
        self.post('reserve','hold',300)
        self.post('reserve','again',201)
        self.post('release','return',50)
        self.post('gst','tax',25)
        self.post('expense','blankcredit',100,vendor='Test',category='Office')
        self.action('approve',Entry.objects.get(kind='expense'))
        t=self.totals()
        self.assertEqual((t['cash'],t['held'],t['available'],t['liability'],t['cost']),(475,250,225,4385,100))
        self.post('bank','line1',500)
        self.post('bank','LINE1',500)
        self.assertEqual(Statement.objects.count(),1)
        self.assertEqual(self.totals()['difference'],-25)

    def test_legacy_admin_cannot_change_live_financial_records(self):
        self.post('payment','protected',125,invoice=self.i.pk,received=self.today,verified='on')
        for obj in [self.i,Payment.objects.get()]:
            url=f'/admin/manage/operations/{obj._meta.model_name}/{obj.pk}/change/'
            self.assertEqual(self.client.post(url,{'amount':'1'}).status_code,403)
        self.assertEqual(self.totals()['cash'],125)
        self.assertEqual(self.totals()['revenue'],24500)

    def test_export_balances_and_private_data(self):
        from .export import payload
        self.post('payment','pending',100,invoice=self.i.pk,received=self.today)
        self.action('reject-receipt',Payment.objects.get())
        self.post('payment','accepted',500,invoice=self.i.pk,received=self.today,verified='on')
        self.post('loan','loan',1200,founder='Charan')
        self.post('expense','paper',118,vendor='Test vendor',category='Office',credit=18)
        cost=Entry.objects.get(kind='expense')
        self.action('approve',cost)
        self.client.post(f'{self.base}settle/{cost.pk}/',{'paid':self.today})
        self.post('bank','bank',500)
        self.action('match',Statement.objects.get(),key=f'P{Payment.objects.get(verified=True).pk}')
        data=report(month_start(self.today))
        exported=payload(data)
        self.assertEqual({r[5] for r in exported['Receipts']},{'Rejected','Verified'})
        self.assertEqual(sum(r[5]-r[6] for r in exported['Invoices']),data['current']['revenue'])
        self.assertEqual(data['current']['profit'],24400)
        self.assertEqual(data['total']['cash'],1582)
        self.assertEqual(data['total']['difference'],1082)
        self.assertEqual(exported['Bank'][0][3],next(r[0] for r in exported['Receipts'] if r[5]=='Verified'))
        for tab in TABS:
            self.assertEqual(self.client.get(self.base+tab+'/').status_code,200)
        # The local export runtime is optional on CI, where the payload checks still run.
        import os
        from pathlib import Path
        from zipfile import ZipFile
        from io import BytesIO
        from xml.etree import ElementTree
        runtime=Path(os.environ.get('HALCAN_NODE_RUNTIME',Path.home()/'.cache/codex-runtimes/codex-primary-runtime/dependencies/node'))
        if (runtime/'bin/node').exists() and (runtime/'node_modules/@oai/artifact-tool').exists():
            response=self.client.get(self.base+'export.xlsx')
            self.assertEqual(response.status_code,200)
            self.assertIn('no-store',response['Cache-Control'])
            with ZipFile(BytesIO(response.content)) as archive:
                self.assertIsNone(archive.testzip())
                sheets=[name for name in archive.namelist() if name.startswith('xl/worksheets/sheet') and name.endswith('.xml')]
                self.assertEqual(len(sheets),10)
                for name in sheets:
                    cells=ElementTree.fromstring(archive.read(name)).findall('.//{*}c')
                    self.assertFalse(any(c.get('t')=='e' for c in cells),name)

    def test_date_boundaries_and_atomic_failures(self):
        self.post('capital','today',300,founder='Eshwar')
        self.client.post(self.base+'new/reserve/',dict(reference='early',date=self.today-timedelta(days=1),amount=100))
        self.post('payment','future',100,invoice=self.i.pk,verified='on',received=self.today+timedelta(days=1))
        self.assertEqual(self.totals()['held'],0)
        self.assertFalse(Payment.objects.exists())
        self.post('expense','no-credit',100,vendor='Supplier',category='Office',credit=101)
        self.post('expense','bad-document',100,vendor='Supplier',category='Office',proof=SimpleUploadedFile('bad.pdf',b'bad'))
        self.assertEqual(Entry.objects.count(),1)

    def test_half_paise_rounding_and_unchanged_signed_total(self):
        proposal=Proposal.objects.create(company=self.company,version=self.sub.proposal.version,owner=self.admin,
            negotiated_price=Decimal('100.25'),terms=self.sub.proposal.terms,scope='Test',
            discount_reason='Test rounding',accepted_at=timezone.now())
        sub=Subscription.objects.create(proposal=proposal,start=self.today,end=self.today+timedelta(days=29))
        generate_invoices(sub,self.admin)
        rows=[i for i in report(month_start(self.today))['bills'] if i.subscription_id==sub.pk]
        self.assertEqual(sum(i.amount for i in rows),Decimal('118.30'))
        self.assertEqual(sum(i.net for i in rows),Decimal('100.25'))
        self.assertEqual(sum(i.tax for i in rows),Decimal('18.05'))
