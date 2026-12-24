from django.contrib import admin,messages
from django.core.exceptions import ValidationError
from django.forms.models import model_to_dict
from core.models import Audit
from .models import *
from .services import activate,generate_invoices,copy_package,create_proposal_for_enquiry
class LoggedAdmin(admin.ModelAdmin):
 def has_module_permission(self,r): return r.user.is_superuser
 def has_view_permission(self,r,obj=None): return r.user.is_superuser
 def has_add_permission(self,r): return r.user.is_superuser
 def has_change_permission(self,r,obj=None): return r.user.is_superuser
 def has_delete_permission(self,r,obj=None): return False
 def save_model(self,r,obj,form,change):
  before=model_to_dict(type(obj).objects.get(pk=obj.pk)) if change else {}
  super().save_model(r,obj,form,change)
  Audit.objects.create(actor=r.user,action=f'{obj._meta.label} {obj.pk}: {before} → {model_to_dict(obj)}')
class ImmutableAdmin(LoggedAdmin):
 def has_change_permission(self,r,obj=None): return r.user.is_superuser and obj is None
@admin.register(Package)
class PackageAdmin(LoggedAdmin):
 list_display=['name','published','archived','industry']
 actions=['duplicate','new_version']
 @admin.action(description='Duplicate packages with all service lines as unpublished copies')
 def duplicate(self,r,qs):
  for p in qs:copy_package(p,r.user)
 @admin.action(description='Create a new editable version with copied service lines')
 def new_version(self,r,qs):
  for p in qs:copy_package(p,r.user,new_version=True)
@admin.register(Subscription)
class SubscriptionAdmin(LoggedAdmin):
 list_display=['id','proposal','start','end','active']
 readonly_fields=['active','cycle']
 def get_readonly_fields(self,request,obj=None):
  if obj and obj.invoice_set.exists():
   return [*self.readonly_fields,'proposal','start','end']
  return self.readonly_fields
 actions=['invoice','start_work']
 @admin.action(description='Generate advance and balance invoices')
 def invoice(self,r,qs):
  for s in qs: generate_invoices(s,r.user)
 @admin.action(description='Activate after verified advance or recorded exception')
 def start_work(self,r,qs):
  for s in qs:
   try:activate(s,r.user)
   except ValidationError as e:self.message_user(r,str(e),messages.ERROR)
class BillingAdmin(LoggedAdmin):
 # Live billing writes must go through signed schedules and Finance validation.
 # Keep the legacy sandbox workflow for the seeded companies.
 def has_change_permission(self,request,obj=None):
  return super().has_change_permission(request,obj) and (obj is None or self.demo(obj))

 def formfield_for_foreignkey(self,db_field,request,**kwargs):
  if db_field.name=='invoice':
   kwargs['queryset']=Invoice.objects.filter(subscription__proposal__company__is_demo=True)
  if db_field.name=='subscription':
   kwargs['queryset']=Subscription.objects.filter(proposal__company__is_demo=True)
  return super().formfield_for_foreignkey(db_field,request,**kwargs)

@admin.register(Payment)
class PaymentAdmin(BillingAdmin):
 list_display=['id','invoice','amount','received','verified','rejected']
 def demo(self,obj): return obj.invoice.subscription.proposal.company.is_demo

 readonly_fields=['verified_by']
 def save_model(self,r,obj,form,change):
  if obj.verified:obj.verified_by=r.user
  super().save_model(r,obj,form,change)
@admin.register(Invoice)
class InvoiceAdmin(BillingAdmin):
 def demo(self,obj): return obj.subscription.proposal.company.is_demo
 list_display=['id','subscription','label','amount','paid','outstanding','due']
 readonly_fields=['paid','outstanding']
class ServiceInline(admin.TabularInline):
 model=PackageService
 extra=0
class InstalmentInline(admin.TabularInline):
 model=InstalmentRule
 extra=0
class VersionAdmin(LoggedAdmin):
 inlines=[ServiceInline,InstalmentInline]
 list_display=['package','number','price']
 def has_change_permission(self,r,obj=None):
  return r.user.is_superuser and (obj is None or not obj.proposal_set.filter(accepted_at__isnull=False).exists())
admin.site.register(PackageVersion,VersionAdmin)
admin.site.register(Terms,ImmutableAdmin)
for m in [Service,PackageService,Proposal,Campaign,Department,Setting,Placement]:admin.site.register(m,LoggedAdmin)

# Account lifecycle stays in the guarded custom account screens.
from django.contrib.auth.models import User,Group
for identity_model in [User,Group]:
 if admin.site.is_registered(identity_model): admin.site.unregister(identity_model)

admin.site.register(CycleQuota,LoggedAdmin)
admin.site.register(QuotaItem,LoggedAdmin)
