from django.urls import path
from . import views

urlpatterns = [
    path('export.xlsx',views.export,name='finance-export'),
    path('',views.panel,name='finance'),
    path('new/<str:kind>/',views.create,name='finance-new'),
    path('settle/<int:pk>/',views.create,{'kind':'settle'},name='finance-settle'),
    path('action/<str:action>/<int:pk>/',views.action,name='finance-action'),
    path('proof/<int:pk>/',views.evidence,name='finance-proof'),
    path('invoice/<int:pk>/',views.invoice,name='finance-invoice'),
    path('<str:tab>/',views.panel,name='finance-tab'),
]
