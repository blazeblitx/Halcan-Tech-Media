from decimal import Decimal

from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings

from core.models import Enquiry
from core.offerings import WEBSITE_TIERS
from operations.models import Invoice, Package, QuotaItem, Subscription


class WebsiteTierTests(TestCase):
    def test_live_demo_prices_and_links(self):
        response = self.client.get('/services/')
        self.assertContains(response, 'class="website-tier"', count=5)
        expected = [
            ('basic', 'Desi Swad', 'desipro.vercel.app', '6,250', '7,375'),
            ('intermediate', 'Halcan Studious', 'halcanstudios.vercel.app', '12,500', '14,750'),
            ('pro', 'Multani Hospital', 'multanihospital.vercel.app', '22,500', '26,550'),
            ('advanced', 'Zestora', 'zestora-rouge.vercel.app', '32,500', '38,350'),
            ('enterprise', 'Halcan Tech Media', 'halcan-tech-media.onrender.com', '60,000', '70,800'),
        ]
        for slug, name, host, fee, total in expected:
            with self.subTest(slug=slug):
                self.assertIsInstance(WEBSITE_TIERS[slug].fee, Decimal)
                row = response.content.decode().split(f'aria-labelledby="web-{slug}"', 1)[1].split('</article>', 1)[0]
                self.assertIn(name, row)
                self.assertIn(f'href="https://{host}/" target="_blank" rel="noopener noreferrer"', row)
                self.assertIn(f'₹{fee}</strong>', row)
                self.assertIn(f'₹{total} incl. 18% GST', row)
                self.assertIn(f'/discuss/?service=website-design&amp;tier={slug}', row)
                self.assertTrue(finders.find(f'core/websites/{slug}.webp'))
                form = self.client.get('/discuss/', {'service': 'website-design', 'tier': slug}).context['form']
                self.assertIn(name, form['brief'].value())
                self.assertEqual(form['service'].value(), 'website-design')
                self.assertIsNone(form['selected_package'].value())
        self.assertContains(self.client.get('/plans/'), '/services/#website-design')
        self.assertFalse(Enquiry.objects.exists())

    def test_tier_only_prefills_known_website_briefs(self):
        for service, slug in [('social', 'basic'), ('website-design', 'unlisted')]:
            form = self.client.get('/discuss/', {'service': service, 'tier': slug}).context['form']
            self.assertFalse(form['brief'].value())

    def test_demo_enquiry_cannot_assign_ownership_activate_or_bill(self):
        result = self.client.post('/discuss/?service=website-design&tier=enterprise', {
            'name': 'Fictional Visitor', 'email': 'demo@example.test', 'service': 'website-design',
            'brief': 'My edited brief', 'tier': 'enterprise', 'fee': '1', 'company': 900,
            'assigned_to': 900, 'active': '1', 'reels': 80,
        })
        self.assertRedirects(result, '/discuss/')
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.brief, 'My edited brief')
        self.assertIsNone(enquiry.company_id)
        self.assertIsNone(enquiry.assigned_to_id)
        self.assertIsNone(enquiry.selected_package_id)
        for model in (Package, Subscription, Invoice, QuotaItem):
            self.assertFalse(model.objects.exists())

    def test_gpu_load_marker_tracks_the_optional_bundle(self):
        for enabled in (True, False):
            with override_settings(HALCAN_AERO_WEBGPU=enabled):
                response = self.client.get('/')
                self.assertContains(response, 'id="aero-engine"', count=int(enabled))
                self.assertContains(response, 'core/aero-shards.js', count=1)
                if enabled:
                    html = response.content.decode()
                    self.assertLess(html.index('core/aero-shards.js'), html.index('id="aero-engine"'))
