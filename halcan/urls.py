from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from core import access, offerings, views as v

urlpatterns = [
    path('', v.public, name='home'),
    path('services/', v.public, {'page': 'services'}, name='services'),
    path('plans/', v.public, {'page': 'plans'}, name='plans'),
    path('website-pricing/', TemplateView.as_view(
        template_name='core/website_pricing.html',
        extra_context={'page': 'website-pricing', 'website_tiers': offerings.WEBSITE_TIERS},
    ), name='website-pricing'),
    path('ba-pricing/', TemplateView.as_view(
        template_name='core/ba_pricing.html',
        extra_context={'page': 'ba-pricing', 'ba_plans': offerings.BA_MONTHLY},
    ), name='ba-pricing'),
    path('discuss/', v.public, {'page': 'discuss'}, name='contact'),
    path('privacy/', TemplateView.as_view(template_name='core/policy.html', extra_context={'page': 'privacy'}), name='privacy'),
    path('cookies/', TemplateView.as_view(template_name='core/policy.html', extra_context={'page': 'cookies'}), name='cookies'),
    path('signin/', v.signin, name='signin'),
    path('signout/', v.signout),
    path('workspace/finance/', include('finance.urls')),
    path('workspace/', v.workspace, name='workspace'),
    path('workspace/<str:section>/', v.workspace, name='workspace-section'),
    path('admin/', v.workspace),
    path('admin/manage/', admin.site.urls),
    path('clients/', include('core.clients')),
    path('work/<int:pk>/', v.item),
    path('service-work/<int:pk>/', v.quota_item),
    path('edit/<str:kind>/', v.edit),
    path('edit/<str:kind>/<int:pk>/', v.edit),
    path('accounts/', access.access_list),
    path('accounts/new/', access.create_account),
    path('accounts/<int:pk>/', v.accounts),
    path('invite/', v.invite),
    path('enquiry/<int:pk>/proposal/', v.start_enquiry),
    path('accept/<str:token>/', v.accept),
]
