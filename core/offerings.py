"""Public service directory. Enquiry interests do not change contracted deliverables."""
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class WebsiteTier:
    name: str
    project: str
    url: str
    scope: str
    fee: Decimal

    @property
    def with_gst(self):
        return self.fee * Decimal('1.18')


# Halcan_Website_Pricing.pdf, page 1. These are one-time estimates, never subscriptions.
WEBSITE_TIERS = {
    'basic': WebsiteTier('Basic', 'Desi Swad', 'https://desipro.vercel.app/',
                         'Landing page with up to six sections and an enquiry form.', Decimal('6250')),
    'intermediate': WebsiteTier('Intermediate', 'Halcan Studious', 'https://halcanstudios.vercel.app/',
                                'Business website with up to five pages, a contact form and a map.', Decimal('12500')),
    'pro': WebsiteTier('Pro', 'Multani Hospital', 'https://multanihospital.vercel.app/',
                       'Corporate website with up to 12 pages, a blog and a gallery.', Decimal('22500')),
    'advanced': WebsiteTier('Advanced', 'Zestora', 'https://zestora-rouge.vercel.app/',
                            'Online store with up to 25 products, a cart and checkout.', Decimal('32500')),
    'enterprise': WebsiteTier('Enterprise Custom', 'Halcan Tech Media', 'https://halcan-tech-media.onrender.com/',
                              'Custom web app with a dashboard, two roles and one workflow.', Decimal('60000')),
}


# Integrated Service & Pricing Guide, model 3. Quoted monthly totals before GST.
# Never recompute these from the independent social media subscription catalogue.
BA_MONTHLY = {
    'Starter': Decimal('26000'),
    'Growth': Decimal('44000'),
    'Professional': Decimal('53000'),
    'Premium': Decimal('71000'),
    'Enterprise': Decimal('89000'),
}


@dataclass(frozen=True)
class Service:
    slug: str
    name: str
    summary: str
    includes: tuple[str, ...]
    steps: tuple[str, ...]
    example_title: str
    example: str
    measure: str


GROUPS = {
    'Social & content': (
        Service(
            'social', 'Social media',
            'Turn the questions your customers ask into posts, reels and conversations on the platforms they use.',
            ('Profile optimisation', 'Captions & hashtags', 'Publishing calendar'),
            ('Review your profiles and find what people already save or share.',
             'Choose repeatable themes and send a week of drafts for approval.',
             'Publish on the agreed channels and review which posts led to enquiries.'),
            'Weekend bookings for a café',
            'A neighbourhood café wants more Saturday bookings. We pair a Friday kitchen reel with a morning menu story and give each a separate booking link.',
            'Compare bookings per link with the previous four weekends. Repeat the format that brings more guests.',
        ),
        Service(
            'video', 'Video production',
            'Shape raw footage into short videos that show the product in use, even with the sound off.',
            ('Shot list', 'Short-form edits', 'Captions & exports'),
            ('Choose one customer question and sketch the opening shot.',
             'Cut your footage into a vertical story with captions and a clear ending.',
             'Review the edit together and export it for reels and shorts.'),
            'Two openings for one product demo',
            'For a luggage brand we cut the same packing demo twice. One edit opens on the empty bag, the other on everything that fits inside.',
            'Compare three-second views and completion rates across similar audiences before choosing the next edit.',
        ),
        Service(
            'content-marketing', 'Content marketing',
            'Help a potential buyer understand their options with useful guides, posts and product stories.',
            ('Topic research', 'Editorial copy', 'Channel adaptations'),
            ('Collect common questions from sales conversations.',
             'Write a useful answer with a relevant next step.',
             'Adapt the piece for each channel and track visits to the offer.'),
            'From sizing guide to fitting request',
            'A furniture shop needs to explain sofa sizes. We write a measuring guide and turn its diagrams into a carousel that leads to a fitting request.',
            'Track readers who open the fitting form and how many go on to submit it.',
        ),
        Service(
            'content-planning', 'Content planning',
            'Give everyone a clear view of what goes live, who owns each draft and when feedback is due.',
            ('Content themes', 'Monthly calendar', 'Creative briefs'),
            ('Map launch dates, seasonal events and production limits.',
             'Assign each idea a format, an owner and a review date.',
             'Check progress weekly and adjust the calendar using audience feedback.'),
            'A four-week collection launch',
            'For a clothing label we schedule a fabric preview, a styling reel, a sizing Q&A and the launch post. Each brief lists the shots the editor needs.',
            'Review missed deadlines and revision rounds to identify where the next launch needs more lead time.',
        ),
    ),
    'Performance & search': (
        Service(
            'ads', 'Performance marketing',
            'Connect ad spend to qualified enquiries across Google and Meta. Your team defines what makes a lead worth pursuing.',
            ('Campaign strategy', 'Audience testing', 'Campaign reporting'),
            ('Agree on a qualified lead and a target cost with your sales team.',
             'Test one offer across channels with separate tracking links.',
             'Compare lead quality with sales feedback before reallocating budget.'),
            'Which campaign earns the next ₹5,000?',
            'Suppose two campaigns each spend ₹5,000. One brings 50 leads and five qualified buyers. The other brings 25 leads and ten qualified buyers.',
            'Divide spend by qualified buyers. Before increasing the budget, check how many of those buyers became paying clients.',
        ),
        Service(
            'google-ads', 'Google Ads',
            'Reach people searching for a specific service and send each search to a page that answers it.',
            ('Keyword groups', 'Search ad copy', 'Conversion reporting'),
            ('Group searches by intent and exclude irrelevant terms.',
             'Match each ad to an offer and verify the enquiry path.',
             'Review search terms and adjust bids against actual bookings.'),
            'A repair shop filters out DIY traffic',
            'We separate “book laptop repair” from “laptop parts” and exclude searches for free tutorials. The booking ad goes directly to available appointments.',
            'Compare spend per confirmed booking before and after the exclusions, keeping location and dates comparable.',
        ),
        Service(
            'meta-ads', 'Meta Ads',
            'Test creative ideas on Instagram and Facebook to find the message that brings the right people to your offer.',
            ('Audience setup', 'Creative variations', 'Lead forms'),
            ('Define an audience, a budget and one campaign goal.',
             'Run two versions of the creative with the same offer.',
             'Review the leads with sales and refine the winning version.'),
            'Trial classes for a fitness studio',
            'We test a coach introduction against a class walkthrough. Both ads invite local viewers to the same introductory session.',
            'Count trial attendees from each ad and divide spend by attendance to compare real acquisition costs.',
        ),
        Service(
            'seo', 'SEO',
            'Help people find your business in organic and local search by making each page answer a clear question.',
            ('Search audit', 'On-page SEO', 'Google Business Profile'),
            ('Check indexing, search queries and gaps in existing pages.',
             'Improve titles, page structure, internal links and local details.',
             'Review search visibility and enquiries after the changes.'),
            'Local searches for a bike workshop',
            'We give cycle servicing its own page with prices, location and booking details, then link it from the workshop’s Google Business Profile.',
            'Compare non-brand search clicks and service bookings over matching periods, allowing time for reindexing.',
        ),
    ),
    'Brand & design': (
        Service(
            'design', 'Graphic design',
            'Make a campaign easy to recognise across posts, carousels and advertising formats.',
            ('Social graphics', 'Carousels', 'Ad variations'),
            ('Choose the message and collect brand assets.',
             'Build the main layout and test legibility on a phone.',
             'Adapt the approved design for each placement.'),
            'One event, three formats',
            'A workshop needs a launch poster, a story reminder and a speaker carousel. We keep the date and registration link visible across all three.',
            'Check whether viewers can identify the date and next step at a glance, then compare registration clicks by format.',
        ),
        Service(
            'brand-identity', 'Brand identity',
            'Define a consistent visual language for the way your business appears online.',
            ('Logo variations', 'Colour & type', 'Brand guidelines'),
            ('Identify the audience and the impression you want to leave.',
             'Explore two visual directions using real applications.',
             'Refine the chosen identity and document how to apply it.'),
            'A bakery opens a second location',
            'We test the same mark on a tiny social avatar, a menu and the website header, then supply light and dark variants with spacing rules.',
            'Check recognisability at small sizes and audit new posts for consistent colour and typography.',
        ),
        Service(
            'ui-ux', 'UI/UX design',
            'Make it easier for people to complete a task, from their first tap to the confirmation screen.',
            ('User flows', 'Wireframes', 'Interactive prototypes'),
            ('Walk through the existing journey and note points of confusion.',
             'Prototype a shorter path including empty and error states.',
             'Observe a task walkthrough and revise the screens that cause hesitation.'),
            'A shorter appointment form',
            'For a booking flow we show available times first, ask for contact details once and preserve the chosen slot when someone fixes an error.',
            'Compare task completion, errors and time to finish in both prototypes.',
        ),
        Service(
            'website-design', 'Website design',
            'Explore our work and compare one-time build costs, from a landing page to a custom web app.',
            ('Site map', 'Responsive layouts', 'Design handoff'),
            ('Map the pages and choose one main action for each.',
             'Sketch content order on mobile before expanding to desktop.',
             'Review a clickable design and prepare assets for development.'),
            'A portfolio that leads to a brief',
            'An architecture studio wants project enquiries. We place a project gallery, service area and budget guidance before a short project form.',
            'Ask visitors to find a relevant build and start a brief. Revise any section where they lose their way.',
        ),
    ),
    'Development & launch': (
        Service(
            'design-to-code', 'Design to code',
            'Translate approved designs into responsive, reusable front-end components.',
            ('Component library', 'Responsive styling', 'Interaction states'),
            ('Inspect design files for spacing, type and reusable patterns.',
             'Build semantic components and add keyboard and motion behaviour.',
             'Compare real screens against the design at multiple widths.'),
            'A pricing table that fits a phone',
            'We turn a wide desktop comparison into expandable mobile rows with the price and package name always visible.',
            'Check the layout at narrow widths and complete a package selection using only the keyboard.',
        ),
        Service(
            'web-development', 'Web development',
            'Build the working parts of your website, from page templates to forms, data storage and account access.',
            ('Front-end build', 'Back-end logic', 'Form validation'),
            ('Define the information each page needs and who can see it.',
             'Connect the interface to the database and validate submissions.',
             'Test successful requests, errors and permissions before release.'),
            'A quote request that reaches sales',
            'A supplier needs project details before a call. We carry the selected product into the quote form and save each request in the team’s inbox.',
            'Test incomplete entries and confirm that only authorised staff can open each request.',
        ),
        Service(
            'web-production', 'Web production',
            'Take a finished build through content entry, quality checks and a coordinated launch.',
            ('Content assembly', 'Device testing', 'Launch checklist'),
            ('Gather approved copy, imagery, page URLs and redirects.',
             'Stage the site and test links, forms and loading on real devices.',
             'Coordinate release and verify the live journeys with your team.'),
            'A campaign page goes live',
            'For a seasonal sale we compress images, verify offer dates and test the checkout link before the first ad sends visitors to the page.',
            'Recheck page speed, broken links and the complete purchase path after release.',
        ),
    ),
}

CHOICES = tuple((item.slug, item.name) for items in GROUPS.values() for item in items)


def services_nav(request):
    from django.conf import settings
    return {'service_groups': GROUPS, 'aero_webgpu_enabled': settings.HALCAN_AERO_WEBGPU}
