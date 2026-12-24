from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone

from operations.models import CycleQuota, Invoice, Package, Payment, Proposal, Subscription

from .clients import active_clients, set_archived
from .models import Company, Cycle, Invite, Profile


class ClientRosterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_official', verbosity=0)
        cls.admin = User.objects.create_superuser('admin@example.test')
        Profile.objects.create(user=cls.admin)
        cls.company = Company.objects.create(name='Fictional Studio', contact='studio@example.test')
        cls.customer = User.objects.create_user('studio@example.test')
        Profile.objects.create(user=cls.customer, company=cls.company)
        cls.version = Package.objects.get(name='Starter').current
        cls.today = timezone.localdate()

    def setUp(self):
        self.client.force_login(self.admin)
        self.url = f'/clients/{self.company.pk}/'

    def cycle(self, start=0, end=10, company=None):
        return Cycle.objects.create(
            company=company or self.company, plan='Legacy', fee=Decimal('5000'),
            platforms='1', reels=3, graphics=1,
            start=self.today + timedelta(days=start), end=self.today + timedelta(days=end),
        )

    def prepare(self):
        response = self.client.post(self.url + 'package/', {'package': self.version.pk})
        self.assertEqual(response.status_code, 302)
        return response.url

    def schedule(self, url, start=0):
        return self.client.post(url, {
            'step': 'schedule', 'confirmed': 'on', 'start': self.today + timedelta(days=start),
            'end': self.today + timedelta(days=start + 29),
        })

    def test_admin_only_and_scoped(self):
        url = self.prepare()
        other = Company.objects.create(name='Other', contact='other@example.test')
        forged = url.replace(self.url, f'/clients/{other.pk}/')
        self.assertEqual(self.schedule(forged).status_code, 404)
        self.assertFalse(Subscription.objects.exists())
        self.client.force_login(self.customer)
        for page in ['/clients/', '/clients/new/', self.url + 'package/', self.url + 'archive/', url]:
            self.assertEqual(self.client.get(page).status_code, 403)
            self.assertEqual(self.client.post(page).status_code, 403)
        with self.assertRaises(PermissionDenied):
            set_archived(self.customer, self.company.pk, True)

    def test_in_service_counts_distinct_clients_today(self):
        self.cycle(-2, 0)
        self.cycle(0, 3)
        other = Company.objects.create(name='Future', contact='future@example.test')
        self.cycle(-5, -1, other)
        self.cycle(1, 4, other)
        page = self.client.get('/clients/?status=active')
        self.assertEqual(page.context['active_count'], 1)
        self.assertContains(page, self.company.name)
        self.assertNotContains(page, other.name)
        self.assertEqual(active_clients(self.today + timedelta(days=1)).count(), 2)

    def test_archive_revokes_access_and_preserves_history(self):
        cycle = self.cycle()
        session = Client()
        session.force_login(self.customer)
        old_session = session.cookies['sessionid'].value
        invite = Invite.objects.create(
            company=self.company, email='invite@example.test', digest='archive-test',
            expires=timezone.now() + timedelta(hours=1),
        )
        pending = User.objects.create_user('pending@example.test', is_active=False)
        profile = Profile.objects.create(user=pending, company=self.company, approval_pending=True)
        self.assertEqual(self.client.get(self.url + 'archive/').status_code, 200)
        self.assertTrue(active_clients().exists())
        self.client.post(self.url + 'archive/')
        self.customer.refresh_from_db()
        profile.refresh_from_db()
        invite.refresh_from_db()
        self.assertTrue(invite.used)
        self.assertFalse(self.customer.is_active or profile.approval_pending)
        self.assertFalse(active_clients().exists())
        self.assertEqual(self.client.get(self.url + 'package/').status_code, 404)
        self.assertContains(self.client.get('/clients/?status=archived'), self.company.name)
        self.client.post(self.url + 'restore/')
        self.customer.refresh_from_db()
        self.assertFalse(self.customer.is_active)
        self.assertTrue(Cycle.objects.filter(pk=cycle.pk).exists())
        self.customer.is_active = True
        self.customer.save()
        session.cookies['sessionid'] = old_session
        self.assertEqual(session.get('/workspace/').status_code, 302)

    def test_new_company_prepares_only_published_draft(self):
        package = Package.objects.get(name='Growth')
        package.archived = True
        package.save()
        data = {'name': 'Example', 'contact': 'sample@example.test', 'package': package.current.pk}
        self.assertEqual(self.client.post('/clients/new/', data).status_code, 200)
        self.assertFalse(Company.objects.filter(name='Example').exists())
        response = self.client.post('/clients/new/', {**data, 'package': self.version.pk})
        draft = Proposal.objects.get(company__name='Example')
        self.assertIsNone(draft.accepted_at)
        self.assertContains(self.client.get(response.url), 'Starter')
        self.assertContains(self.client.get('/clients/'), 'Review')
        self.assertFalse(User.objects.filter(username=data['contact']).exists())
        self.assertFalse(Cycle.objects.exists())

    def test_package_payment_gate_then_change_preserves_signed_period(self):
        url = self.prepare()
        self.assertEqual(url, self.prepare())
        self.assertEqual(self.schedule(url).status_code, 302)
        advance = Invoice.objects.get(required_before_work=True)
        self.assertEqual(advance.amount, Decimal('10149.30'))
        self.assertEqual(Invoice.objects.count(), 2)
        self.assertContains(self.client.post(url, {'step': 'activate'}), 'Verify advance')
        self.assertFalse(Cycle.objects.exists())
        payment = Payment.objects.create(
            invoice=advance, amount=advance.amount, received=self.today, reference='demo',
        )
        self.assertContains(self.client.post(url, {'step': 'activate'}), 'Verify advance')
        payment.verified = True
        payment.verified_by = self.admin
        payment.save()
        self.assertEqual(self.client.post(url, {'step': 'activate'}).status_code, 302)
        self.assertEqual(CycleQuota.objects.get(category='Reel').contracted, 12)
        self.assertEqual(active_clients().count(), 1)
        first = Proposal.objects.get()
        snapshot = first.contract_snapshot
        self.version = Package.objects.get(name='Growth').current
        change = self.prepare()
        self.assertContains(self.schedule(change), 'overlaps existing service')
        self.assertEqual(self.schedule(change, start=30).status_code, 302)
        self.assertEqual(self.client.post(change, {
            'step': 'activate', 'exception': 'Authorised test exception',
        }).status_code, 302)
        first.refresh_from_db()
        self.assertEqual(first.contract_snapshot, snapshot)
        self.assertEqual(first.subscription.cycle.plan, 'Starter')
        self.assertEqual(active_clients().count(), 1)
        self.assertContains(self.client.get('/clients/'), 'Growth starts')
        self.assertEqual(Cycle.objects.count(), 2)
