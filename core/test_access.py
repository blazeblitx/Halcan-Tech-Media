from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from .models import Audit, Company, Invite, Profile


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class AccessTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin@example.test')
        self.company = Company.objects.create(name='Fictional showroom', contact='client@example.test')
        Profile.objects.create(user=self.admin)
        self.client.force_login(self.admin)
        self.credentials = {'email': 'New@example.test', 'password': 'Sample-password-123'}
        self.new = '/accounts/new/'

    def create(self, **scope):
        response = self.client.post(self.new, {**self.credentials, **scope})
        self.assertRedirects(response, '/accounts/')
        account = User.objects.get(username='new@example.test')
        self.assertTrue(account.check_password(self.credentials['password']))
        self.assertFalse(account.is_active)
        self.assertTrue(account.profile.approval_pending)
        self.assertFalse(Audit.objects.filter(action__contains=self.credentials['password']).exists())
        return account

    def test_client_pending_approval_then_suspend_and_restore(self):
        account = self.create(company=self.company.pk)
        url = f'/accounts/{account.pk}/'
        pending = self.client.get('/accounts/')
        self.assertContains(pending, 'Awaiting approval · 1')
        self.assertContains(pending, self.company.name)
        visitor = Client()
        self.assertEqual(visitor.post('/signin/', self.credentials).status_code, 200)
        self.assertEqual(visitor.get('/workspace/').status_code, 302)
        self.assertRedirects(self.client.post(url, {'action': 'approve'}), '/accounts/')
        self.assertRedirects(visitor.post('/signin/', self.credentials), '/workspace/')
        self.assertEqual(visitor.get('/accounts/').status_code, 403)
        self.assertRedirects(self.client.post(url, {'action': 'suspend'}), '/accounts/')
        self.assertRedirects(self.client.post(url, {'action': 'restore'}), '/accounts/')
        # A cookie that predates suspension cannot be reused after restoration.
        self.assertEqual(visitor.get('/workspace/').status_code, 302)
        self.assertRedirects(visitor.post('/signin/', self.credentials), '/workspace/')

    def test_denial_and_stale_approval(self):
        account = self.create(sales='on')
        url = f'/accounts/{account.pk}/'
        self.assertRedirects(self.client.post(url, {'action': 'deny'}), '/accounts/')
        self.assertContains(self.client.get('/accounts/'), 'Awaiting approval · 0')
        self.assertContains(self.client.post(url, {'action': 'approve'}), 'Review its current status')
        self.assertNotIn('_auth_user_id', Client().post('/signin/', self.credentials).wsgi_request.session)
        account.refresh_from_db()
        self.assertFalse(account.is_active)
        self.assertFalse(account.profile.approval_pending)

    def test_staff_cannot_create_approve_or_invite(self):
        account = self.create(delivery='on')
        staff = User.objects.create_user('staff@example.test')
        Profile.objects.create(user=staff, sales=True)
        browser = Client()
        browser.force_login(staff)
        for url in ['/invite/', self.new, '/accounts/', f'/accounts/{account.pk}/']:
            with self.subTest(url=url):
                self.assertEqual(browser.get(url).status_code, 403)
                self.assertEqual(browser.post(url, {'action': 'approve'}).status_code, 403)
        account.refresh_from_db()
        self.assertFalse(account.is_active)

    def test_mixed_roles_archived_company_and_case_insensitive_duplicates(self):
        archived = Company.objects.create(name='Previous client', contact='old@example.test', archived=True)
        for data in [
            {}, {'company': self.company.pk, 'sales': 'on'},
            {'company': self.company.pk, 'admin': 'on'}, {'company': archived.pk},
            {'sales': 'on', 'password': 'short'}, {'delivery': 'on', 'email': 'ADMIN@example.test'},
        ]:
            result = self.client.post(self.new, {**self.credentials, **data})
            self.assertTrue(result.context['form'].errors)
            self.assertNotContains(result, self.credentials['password'])
        self.assertEqual(User.objects.count(), 1)
        self.assertNotContains(self.client.get(self.new), archived.name)
        self.assertContains(self.client.get(self.new + f'?company={self.company.pk}'), self.company.name)
        self.assertEqual(self.client.post('/invite/', {
            'email': self.credentials['email'], 'company': self.company.pk, 'delivery': 'on',
        }).status_code, 200)
        self.assertFalse(Invite.objects.exists())

    def test_invitation_single_use_and_requires_approval(self):
        issued = self.client.post('/invite/', {'email': self.credentials['email'], 'sales': 'on'})
        link = issued.context['link']
        visitor = Client()
        self.assertContains(visitor.get(link), 'Request access')
        self.assertRedirects(visitor.post(link, {
            'password': self.credentials['password'], 'admin': 'on', 'company': self.company.pk,
        }), '/signin/')
        self.assertEqual(visitor.get(link).status_code, 404)
        self.assertEqual(visitor.get('/workspace/').status_code, 302)
        account = User.objects.get(username='new@example.test')
        self.assertFalse(account.is_active)
        self.assertTrue(account.profile.sales)
        self.assertIsNone(account.profile.company)
        self.assertFalse(account.is_superuser)
        self.client.post(f'/accounts/{account.pk}/', {'action': 'approve'})
        self.assertRedirects(visitor.post('/signin/', self.credentials), '/workspace/')

    def test_role_changes_cannot_approve_or_remove_last_admin(self):
        account = self.create(sales='on')
        self.client.post(f'/accounts/{account.pk}/', {'action': 'update', 'delivery': 'on'})
        account.refresh_from_db()
        self.assertTrue(account.profile.delivery)
        self.assertFalse(account.profile.sales)
        self.assertTrue(account.profile.approval_pending)
        self.assertFalse(account.is_active)
        for action in ['suspend', 'update']:
            response = self.client.post(f'/accounts/{self.admin.pk}/', {'action': action, 'sales': 'on'})
            self.assertContains(response, 'last active administrator')
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active and self.admin.is_superuser)

    def test_access_actions_require_csrf(self):
        browser = Client(enforce_csrf_checks=True)
        browser.force_login(self.admin)
        self.assertEqual(browser.post(self.new, {**self.credentials, 'sales': 'on'}).status_code, 403)
