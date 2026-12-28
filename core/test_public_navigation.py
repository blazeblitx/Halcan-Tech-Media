from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from core.models import Enquiry, Profile
from operations.models import Invoice, Package, QuotaItem, Subscription


class PublicNavigationTests(TestCase):
    def test_public_links_and_designer_credit(self):
        tabs = {
            'home': 'Home', 'services': 'Services', 'plans': 'Pricing',
            'website-pricing': 'Website Pricing', 'ba-pricing': 'BA Pricing',
        }
        for current in tabs:
            with self.subTest(page=current):
                response = self.client.get(reverse(current))
                self.assertEqual(response.status_code, 200)
                header = response.content.decode().split('<header', 1)[1].split('</header>', 1)[0]
                self.assertEqual(header.count('aria-current="page"'), 1)
                for route, title in tabs.items():
                    self.assertIn(f'href="{reverse(route)}"', header)
                    self.assertIn(f'>{title}</a>', header)
                self.assertIn(f'aria-current="page">{tabs[current]}</a>', header)
                self.assertIn('href="/discuss/"', header)
                self.assertIn('href="/signin/"', header)
                self.assertContains(response, 'href="https://github.com/blazeblitx"', count=1)
                self.assertContains(response, 'Designed by <strong>CharanTeja</strong>')
                footer = response.content.decode().split('<footer', 1)[1].split('</footer>', 1)[0]
                self.assertNotIn('<details', footer)
                self.assertIn('aria-label="Services"', footer)
                self.assertEqual(footer.count('href="/services/#'), 15)
                self.assertIn('aria-label="Halcan Tech Media home"', footer)
                self.assertIn('© ', footer)
                self.assertIn('class="designer-credit"', footer)
                self.assertIn('href="/plans/">Packages', footer)
                self.assertIn('href="/discuss/">Contact', footer)
                self.assertIn('data-settings', footer)
                self.assertIn('data-aero-toggle', footer)
                self.assertIn('href="#top"', footer)
                self.assertContains(response, 'id="directory"', count=1)
                self.assertContains(response, 'href="/privacy/"')
                self.assertContains(response, 'href="/cookies/"')

    def test_pricing_links_are_informational_only(self):
        web = self.client.get(reverse('website-pricing'))
        self.assertContains(web, 'class="website-tier"', count=5)
        self.assertContains(web, '<h2 id="web-', count=5)
        self.assertContains(web, 'https://zestora-rouge.vercel.app/')
        ba = self.client.get(reverse('ba-pricing'))
        for price in ['26,000', '44,000', '53,000', '71,000', '89,000']:
            self.assertContains(ba, f'₹{price}')
        self.assertContains(ba, '₹15,000–₹30,000')
        self.assertContains(ba, '₹45,000–₹80,000')
        self.assertContains(ba, '₹60,000–₹1,00,000')
        self.assertContains(ba, '2–4% profit share')
        self.assertContains(ba, '/discuss/?interest=business-analysis')
        form = self.client.get(reverse('contact'), {'interest': 'business-analysis'}).context['form']
        self.assertIn('business analyst', form['brief'].value())
        self.assertIsNone(form['selected_package'].value())
        for route in ['ba-pricing', 'website-pricing']:
            self.assertEqual(self.client.post(reverse(route), {'company': '1', 'price': '1'}).status_code, 405)
        for model in (Enquiry, Package, Subscription, Invoice, QuotaItem):
            self.assertFalse(model.objects.exists())

    def test_public_navigation_does_not_replace_staff_navigation(self):
        user = User.objects.create_user('navigation@example.test')
        Profile.objects.create(user=user, sales=True)
        self.client.force_login(user)
        self.assertContains(self.client.get('/ba-pricing/'), 'href="/workspace/"')
        workspace = self.client.get('/workspace/')
        self.assertContains(workspace, 'href="/workspace/sales/"')
        self.assertNotContains(workspace, 'href="/accounts/"')
        self.assertNotContains(workspace, 'href="/ba-pricing/"')
        self.assertNotContains(workspace, 'aria-label="Services"')
