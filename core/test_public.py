"""Public directory and service requests use the same approved service keys."""
from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase

from .models import Enquiry, Profile
from .offerings import CHOICES, GROUPS


class ServiceDirectoryTests(TestCase):
    def test_directory_contains_only_supported_services(self):
        allowed = {
            'social', 'video', 'content-planning', 'content-marketing',
            'ads', 'meta-ads', 'google-ads', 'seo',
            'design', 'brand-identity', 'ui-ux', 'website-design',
            'web-production', 'web-development', 'design-to-code',
        }
        self.assertCountEqual([key for key, _ in CHOICES], allowed)
        response = self.client.get('/services/')
        self.assertContains(response, 'core/services.min.js', count=1)
        self.assertContains(response, 'Illustrative example', count=len(allowed))
        for services in GROUPS.values():
            for service in services:
                with self.subTest(key=service.slug):
                    self.assertEqual(len(service.steps), 3)
                    self.assertContains(response, f'id="service-{service.slug}"', count=1)
                    self.assertContains(response, f'href="/discuss/?service={service.slug}"')
                    self.assertContains(response, service.example_title)
                    form = self.client.get('/discuss/', {'service': service.slug})
                    self.assertContains(form, f'value="{service.slug}" selected')

    def test_falcon_and_footer(self):
        for path in ['/', '/services/', '/plans/', '/signin/', '/discuss/', '/privacy/', '/cookies/']:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, 'href="/privacy/"')
                self.assertContains(response, 'href="/cookies/"')
                self.assertContains(response, 'id="cookie-settings"', count=1)
                self.assertNotIn('halcan_finish', response.cookies)
                if path != '/services/':
                    self.assertNotContains(response, 'core/services.min.js')
                if path in ['/privacy/', '/cookies/']:
                    self.assertNotContains(response, 'three.min.js')
                else:
                    self.assertContains(response, 'core/falcon.js')
                    for finish in ['chrome', 'cobalt', 'outline']:
                        self.assertContains(response, f'data-finish="{finish}"')
        policy = self.client.get('/cookies/')
        self.assertContains(policy, settings.SESSION_COOKIE_NAME)
        self.assertContains(policy, settings.CSRF_COOKIE_NAME)
        for age in (settings.SESSION_COOKIE_AGE, settings.CSRF_COOKIE_AGE):
            self.assertContains(policy, f'{age // 86400} days')

    def test_invalid_service_rejected_and_choice_scoped_to_assignee(self):
        first = User.objects.create_user('first@example.test')
        second = User.objects.create_user('second@example.test')
        for rep in (first, second):
            Profile.objects.create(user=rep, sales=True)
        payload = dict(name='Demo', email='guest@example.test', brief='A test project',
                       service='unsupported', assigned_to=second.pk)
        error = self.client.post('/discuss/', payload)
        self.assertIn('service', error.context['form'].errors)
        self.assertFalse(Enquiry.objects.exists())
        payload['service'] = 'web-development'
        self.assertRedirects(self.client.post('/discuss/', payload), '/discuss/')
        enquiry = Enquiry.objects.get()
        self.assertIsNone(enquiry.selected_package_id)
        self.assertIsNone(enquiry.assigned_to_id)
        self.assertEqual(enquiry.service, 'web-development')
        enquiry.assigned_to = first
        enquiry.save()
        self.client.force_login(first)
        self.assertContains(self.client.get('/workspace/'), 'Web development')
        self.client.force_login(second)
        self.assertNotContains(self.client.get('/workspace/'), 'Web development')
        self.assertEqual(self.client.get(f'/edit/enquiry/{enquiry.pk}/').status_code, 403)

    def test_aero_background_public_only_and_home_intensity(self):
        for path, intensity in [('/', 'full'), ('/services/', 'ambient'), ('/plans/', 'ambient'),
                                ('/discuss/', 'ambient'), ('/privacy/', 'ambient'), ('/cookies/', 'ambient')]:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertContains(response, 'id="aero-background"', count=1)
                self.assertContains(response, f'data-intensity="{intensity}"')
                self.assertContains(response, 'core/aero-shards.js', count=1)
                self.assertContains(response, 'class="aero-preview"', count=1)
                self.assertContains(response, 'class="aero-webgpu"')
                if response.context['aero_webgpu_enabled']:
                    self.assertContains(response, 'core/aero-webgpu.min.js')
                else:
                    self.assertNotContains(response, 'core/aero-webgpu.min.js')
                self.assertContains(response, 'data-aero-toggle')
        self.assertNotContains(self.client.get('/signin/'), 'id="aero-background"')
        user = User.objects.create_user('motion-test@example.test')
        Profile.objects.create(user=user,sales=True)
        self.client.force_login(user)
        self.assertNotContains(self.client.get('/workspace/'), 'id="aero-background"')

    def test_stroke_text_keeps_public_headings_and_removes_label_dots(self):
        for path in ['/', '/services/', '/plans/', '/discuss/', '/privacy/', '/cookies/']:
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertContains(page, 'core/headings.min.js', count=1)
                self.assertContains(page, '<h1 data-stroke-heading>')
                self.assertNotContains(page, '<i></i>')
        self.assertContains(self.client.get('/'), 'Your growth.<br><em>Our strategy.</em>')
        self.assertContains(self.client.get('/services/'), 'What we <em>do.</em>')
        self.assertNotContains(self.client.get('/signin/'), 'core/headings.min.js')
