"""End-to-end checks across package selection, approval and delivery."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from operations.models import CycleQuota, Invoice, Package, Payment, Placement, Proposal
from .models import Company, Deliverable, Enquiry, Profile


class PortalFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_official')
        cls.admin = User.objects.create_superuser('owner@example.test')
        Profile.objects.create(user=cls.admin)
        cls.editor = User.objects.create_user('editor@example.test')
        Profile.objects.create(user=cls.editor, delivery=True)
        cls.customer = User.objects.create_user('buyer@example.test')
        cls.company = Company.objects.create(name='Fictional A', contact='a@example.test')
        Profile.objects.create(user=cls.customer, company=cls.company)
        cls.other = Company.objects.create(name='Fictional B', contact='b@example.test')
        cls.growth = Package.objects.get(name='Growth')

    def request_package(self):
        self.client.force_login(self.customer)
        self.assertContains(self.client.get('/discuss/', {'package': self.growth.pk}),
                            f'value="{self.growth.pk}" selected')
        response = self.client.post('/discuss/', {
            'name': 'Demo', 'email': self.other.contact, 'business': self.other.name,
            'company': self.other.pk, 'assigned_to': self.editor.pk, 'status': 'Won',
            'brief': 'Add a second channel', 'selected_package': self.growth.pk, 'service': 'website-design',
        })
        self.assertRedirects(response, '/workspace/#requests')
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.company, self.company)
        self.assertEqual(enquiry.business, self.company.name)
        self.assertEqual(enquiry.email, self.customer.username)
        self.assertIsNone(enquiry.assigned_to)
        self.assertEqual(enquiry.status, 'New')
        self.assertEqual(enquiry.service, 'website-design')
        self.assertContains(self.client.get('/workspace/'), 'Website design · Growth')
        return enquiry

    def test_client_request_through_activation_and_delivery(self):
        enquiry = self.request_package()
        self.client.force_login(self.admin)
        dashboard = self.client.get('/admin/').context
        self.assertEqual(dashboard['active_count'], 0)
        self.assertEqual(list(dashboard['selections']), [{'selected_package__name': 'Growth', 'count': 1}])
        link = self.client.post(f'/enquiry/{enquiry.pk}/proposal/').url
        self.assertEqual(Company.objects.count(), 2)
        self.assertEqual(Proposal.objects.get().company, self.company)
        today = timezone.localdate()
        self.assertRedirects(self.client.post(link, {
            'step': 'schedule', 'confirmed': 'on', 'start': today, 'end': today + timedelta(days=29),
        }), link)
        self.assertEqual(sum(i.amount for i in Invoice.objects.all()), Decimal('24500.00'))
        self.assertContains(self.client.post(link, {'step': 'activate'}), 'Verify advance')
        advance = Invoice.objects.get(required_before_work=True)
        Payment.objects.create(invoice=advance, amount=advance.amount, received=today,
                               verified=True, verified_by=self.admin, reference='fictional')
        self.assertRedirects(self.client.post(link, {'step': 'activate'}), '/clients/')
        self.assertEqual(self.client.get('/admin/').context['active_count'], 1)
        period = self.company.cycle_set.get()
        self.assertEqual(self.client.post(f'/edit/cycle/{period.pk}/', {'plan': 'Changed'}).status_code, 403)
        reel = Deliverable.objects.create(
            cycle=period, title='Demo reel', kind='Reel', platform='Instagram',
            assignee=self.editor, due=today, edits_complete=True,
        )
        for platform in ['Instagram', 'Facebook']:
            Placement.objects.create(deliverable=reel, platform=platform, url='https://example.test/reel')
        self.client.force_login(self.customer)
        page = self.client.get('/workspace/')
        self.assertEqual(page.context['cards'][0]['reels_left'], 14)
        self.assertEqual(CycleQuota.objects.get(category='Reel').remaining, 14)
        self.assertNotContains(page, 'Sales CRM')

    def test_client_requests_are_private_and_not_linked_by_email(self):
        self.request_package()
        self.client.logout()
        self.client.post('/discuss/', {
            'name': 'Guest', 'business': self.company.name, 'email': self.customer.username,
            'brief': 'Public submission', 'company': self.company.pk, 'selected_package': self.growth.pk,
        })
        self.assertIsNone(Enquiry.objects.get(name='Guest').company)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get('/workspace/').context['enquiries'].count(), 1)
        other = User.objects.create_user('second@example.test')
        Profile.objects.create(user=other, company=self.other)
        self.client.force_login(other)
        page = self.client.get('/workspace/')
        self.assertNotContains(page, 'Your service and package requests')
        self.assertNotContains(page, 'Website design · Growth')
        self.assertFalse(page.context['enquiries'].exists())

    def test_withdrawn_plan_cannot_be_requested_or_converted(self):
        enquiry = self.request_package()
        self.growth.archived = True
        self.growth.save()
        response = self.client.post('/discuss/', {
            'name': 'Test', 'brief': 'Brief', 'selected_package': self.growth.pk,
        })
        self.assertTrue(response.context['form'].has_error('selected_package'))
        self.assertEqual(Enquiry.objects.count(), 1)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.post(f'/enquiry/{enquiry.pk}/proposal/'), '/admin/')
        self.assertFalse(Proposal.objects.exists())
