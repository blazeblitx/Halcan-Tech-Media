from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from core.models import Company, Lead, Profile, Enquiry
from operations.models import Invoice, PackageVersion, Payment, Proposal, Subscription, Campaign


class WorkspaceSectionsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_official')
        cls.admin = User.objects.create_superuser('admin-section@example.test')
        cls.rep = User.objects.create_user('rep-section@example.test')
        cls.other = User.objects.create_user('other-section@example.test')
        cls.client_user = User.objects.create_user('client-section@example.test')
        cls.company = Company.objects.create(name='Fictional Billing Co', contact='billing@example.test')
        for user in [cls.admin, cls.rep, cls.other, cls.client_user]:
            Profile.objects.create(user=user, sales=user in (cls.rep, cls.other),
                                   company=cls.company if user == cls.client_user else None)
        cls.today = timezone.localdate()

    def test_admin_sections_are_independent_and_permission_scoped(self):
        Lead.objects.create(owner=self.rep, name='Unique private prospect', followup=self.today)
        Enquiry.objects.create(name='Unique inbound enquiry', assigned_to=self.other)
        self.client.force_login(self.admin)
        overview = self.client.get('/workspace/')
        self.assertNotContains(overview, 'Unique private prospect')
        self.assertNotContains(overview, 'Unique inbound enquiry')
        for section in ('sales', 'enquiries', 'periods', 'delivery', 'billing', 'campaigns', 'activity'):
            with self.subTest(section=section):
                self.assertEqual(self.client.get(f'/workspace/{section}/').status_code, 200)
        self.assertContains(self.client.get('/workspace/sales/'), 'Unique private prospect')
        self.assertContains(self.client.get('/workspace/enquiries/'), 'Unique inbound enquiry')
        self.assertNotContains(self.client.get('/workspace/enquiries/'), 'Unique private prospect')
        self.assertNotContains(self.client.get('/workspace/billing/'), 'Unique inbound enquiry')
        self.client.force_login(self.rep)
        self.assertContains(self.client.get('/workspace/sales/'), 'Unique private prospect')
        self.assertNotContains(self.client.get('/workspace/enquiries/'), 'Unique inbound enquiry')
        for section in ('billing', 'periods', 'activity', 'delivery', 'campaigns'):
            self.assertEqual(self.client.get(f'/workspace/{section}/').status_code, 403)
        self.client.force_login(self.client_user)
        self.assertEqual(self.client.get('/workspace/sales/').status_code, 403)
        self.assertEqual(self.client.get('/workspace/billing/').status_code, 403)

    def test_prospect_details_are_optional_validated_and_searchable(self):
        self.client.force_login(self.rep)
        payload = dict(name='New prospect', business='Fictional Studio', email='prospect@example.test',
                       phone='0123456789', source='Referral', progress='New', priority='High',
                       budget='12500.25', followup=self.today, last_contacted=self.today,
                       next_action='Share scope', owner=self.other.pk)
        self.assertEqual(self.client.post('/edit/lead/', payload).status_code, 302)
        lead = Lead.objects.get()
        self.assertEqual(lead.owner, self.rep)
        self.assertEqual(lead.budget, Decimal('12500.25'))
        self.assertContains(self.client.get('/workspace/sales/?q=Fictional'), 'Share scope')
        self.assertNotContains(self.client.get('/workspace/sales/?q=not-found'), 'Share scope')
        for invalid in ({'budget': '-1'}, {'last_contacted': self.today + timedelta(days=1)}):
            self.assertEqual(self.client.post('/edit/lead/', payload | invalid).status_code, 200)
        self.assertEqual(Lead.objects.count(), 1)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get('/workspace/sales/?q=Fictional'), 'New prospect')

    def test_overdue_billing_excludes_unverified_payments_and_ad_spend(self):
        version = PackageVersion.objects.first()
        proposal = Proposal.objects.create(company=self.company, version=version,
            owner=self.admin, negotiated_price=version.price, scope=version.inclusions, terms=version.terms)
        subscription = Subscription.objects.create(proposal=proposal, start=self.today, end=self.today+timedelta(days=30))
        invoice = Invoice.objects.create(subscription=subscription, label='Late advance',
            amount=Decimal('1000'), due=self.today-timedelta(days=1))
        Invoice.objects.create(subscription=subscription, label='Future balance',
            amount=Decimal('500'), due=self.today+timedelta(days=2))
        Payment.objects.create(invoice=invoice, amount=Decimal('300'), received=self.today,
            verified=True, verified_by=self.admin, reference='fictional verified')
        Payment.objects.create(invoice=invoice, amount=Decimal('200'), received=self.today,
            verified=False, reference='fictional pending')
        Campaign.objects.create(company=self.company, manager=self.admin, name='Demo ad', platform='Meta',
            objective='Awareness', planned_budget=Decimal('9000'), reported_spend=Decimal('7000'),
            start=self.today, end=self.today+timedelta(days=2))
        self.client.force_login(self.admin)
        response = self.client.get('/workspace/billing/?status=overdue')
        self.assertEqual(response.context['invoiced'], Decimal('1500'))
        self.assertEqual(response.context['paid'], Decimal('300'))
        self.assertEqual(response.context['outstanding'], Decimal('1200'))
        self.assertEqual(response.context['overdue_total'], Decimal('700'))
        self.assertEqual(response.context['overdue_clients'][0]['amount'], Decimal('700'))
        self.assertContains(response, 'Late advance')
        self.assertNotContains(response, 'Future balance')
        self.assertNotContains(response, 'Demo ad')
        self.assertContains(self.client.get('/workspace/campaigns/'), 'Demo ad')

    def test_pixel_pricing_keeps_official_links_and_server_rendered_terms(self):
        response = self.client.get('/plans/')
        self.assertContains(response, 'plans.min.js')
        self.assertContains(response, 'Custom quote')
        self.assertContains(response, 'Fees exclude applicable GST')
        for name in ('Starter', 'Growth', 'Professional', 'Premium', 'Enterprise'):
            self.assertContains(response, 'Choose ' + name)
        for version in response.context['plans']:
            self.assertContains(response, f'/discuss/?package={version.package_id}')
