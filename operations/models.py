from decimal import Decimal
from django.core.validators import MinValueValidator,MaxValueValidator
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from core.models import Company,Cycle,Enquiry

class Service(models.Model):
 name=models.CharField(max_length=120,unique=True)
 category=models.CharField(max_length=60)
 def __str__(self): return self.name
class Package(models.Model):
 name=models.CharField(max_length=100)
 description=models.TextField(blank=True)
 audience=models.TextField(blank=True)
 published=models.BooleanField(default=False)
 archived=models.BooleanField(default=False)
 promotional=models.BooleanField(default=False)
 industry=models.CharField(max_length=100,blank=True)
 def __str__(self): return self.name
 @property
 def current(self): return self.versions.order_by('-number').first()
class Terms(models.Model):
 number=models.PositiveIntegerField(unique=True)
 text=models.TextField()
 created=models.DateTimeField(auto_now_add=True)
 def __str__(self): return f'Terms v{self.number}'
class PackageVersion(models.Model):
 package=models.ForeignKey(Package,on_delete=models.PROTECT,related_name='versions')
 number=models.PositiveIntegerField()
 price=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal('0'))])
 platforms=models.CharField(max_length=20)
 reels=models.PositiveIntegerField()
 graphics=models.PositiveIntegerField()
 inclusions=models.TextField()
 advance_percent=models.DecimalField(max_digits=5,decimal_places=2,default=70,validators=[MinValueValidator(0),MaxValueValidator(100)])
 balance_days=models.PositiveIntegerField(default=15)
 tax_percent=models.DecimalField(max_digits=5,decimal_places=2,default=0)
 terms=models.ForeignKey(Terms,on_delete=models.PROTECT)
 class Meta: constraints=[models.UniqueConstraint(fields=['package','number'],name='package_version_unique')]
 @property
 def advance(self): return (self.price*self.advance_percent/100).quantize(Decimal('.01'))
 @property
 def balance(self): return self.price-self.advance
 def __str__(self): return f'{self.package} v{self.number}'
 def clean(self):
  if self.tax_percent is not None and self.tax_percent < 0:
   raise ValidationError({'tax_percent':'GST cannot be negative.'})
  if self.pk and Proposal.objects.filter(version_id=self.pk,accepted_at__isnull=False).exists():
   old=type(self).objects.get(pk=self.pk)
   if any(getattr(old,f.attname)!=getattr(self,f.attname) for f in self._meta.fields):
    raise ValidationError('This version belongs to an accepted agreement. Create a new version.')
 def save(self,*args,**kwargs):
  self.clean()
  return super().save(*args,**kwargs)
class PackageService(models.Model):
 version=models.ForeignKey(PackageVersion,on_delete=models.PROTECT)
 service=models.ForeignKey(Service,on_delete=models.PROTECT)
 quantity=models.PositiveIntegerField(default=1)
 recurrence=models.CharField(max_length=20,choices=[('monthly','Monthly'),('once','One time')],default='monthly')
 optional=models.BooleanField(default=False)
 price=models.DecimalField(max_digits=12,decimal_places=2,default=0)
 def clean(self):
  if self.version_id and Proposal.objects.filter(version_id=self.version_id,accepted_at__isnull=False).exists():
   raise ValidationError('Services on accepted versions are locked. Create a new package version.')
 def save(self,*args,**kwargs):
  self.clean()
  return super().save(*args,**kwargs)
 def delete(self,*args,**kwargs):
  self.clean()
  return super().delete(*args,**kwargs)
class Proposal(models.Model):
 enquiry=models.OneToOneField(Enquiry,on_delete=models.PROTECT,null=True,blank=True)
 company=models.ForeignKey(Company,on_delete=models.PROTECT)
 version=models.ForeignKey(PackageVersion,on_delete=models.PROTECT)
 owner=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
 negotiated_price=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal('0'))])
 scope=models.TextField()
 accepted_at=models.DateTimeField(null=True,blank=True)
 terms=models.ForeignKey(Terms,on_delete=models.PROTECT)
 discount_reason=models.TextField(blank=True)
 custom_reels=models.PositiveIntegerField(null=True,blank=True)
 custom_graphics=models.PositiveIntegerField(null=True,blank=True)
 custom_platforms=models.CharField(max_length=20,blank=True)
 custom_services=models.JSONField(default=list,blank=True,help_text='List of objects: name, quantity, recurrence, optional, price. Replaces package service lines when supplied.')
 contract_snapshot=models.JSONField(default=dict,editable=False)
 def clean(self):
  if self.pk:
   old=type(self).objects.get(pk=self.pk)
   if old.accepted_at and any(getattr(old,f.attname)!=getattr(self,f.attname) for f in self._meta.fields):
    raise ValidationError('Accepted agreements are immutable. Create a new proposal for changes.')
  if self.version_id and self.negotiated_price is not None and self.negotiated_price<self.version.price and not self.discount_reason.strip():
   raise ValidationError('Record the authorized discount reason.')
  if not isinstance(self.custom_services,list): raise ValidationError('Custom services must be a list.')
  for line in self.custom_services:
   if not isinstance(line,dict) or not line.get('name') or not isinstance(line.get('quantity'),int) or line['quantity']<0:
    raise ValidationError('Each custom service requires a name and a non-negative integer quantity.')
 def save(self,*args,**kwargs):
  self.clean()
  if self.accepted_at and not self.contract_snapshot:
   v=self.version
   lines=self.custom_services or [dict(name=l.service.name,quantity=l.quantity,recurrence=l.recurrence,optional=l.optional,price=str(l.price)) for l in v.packageservice_set.select_related('service')]
   self.contract_snapshot=dict(package=v.package.name,version=v.number,price=str(self.negotiated_price),reels=self.custom_reels if self.custom_reels is not None else v.reels,graphics=self.custom_graphics if self.custom_graphics is not None else v.graphics,platforms=self.custom_platforms or v.platforms,scope=self.scope,services=lines,terms=self.terms.text,terms_version=self.terms.number,advance_percent=str(v.advance_percent),tax_percent=str(v.tax_percent),balance_days=v.balance_days,instalments=[{'label':r.label,'percent':str(r.percent),'days_from_start':r.days_from_start,'required_before_work':r.required_before_work} for r in v.instalment_rules.all()])
  return super().save(*args,**kwargs)
 def __str__(self): return f'Proposal {self.pk} · {self.company}'
class Subscription(models.Model):
 proposal=models.OneToOneField(Proposal,on_delete=models.PROTECT)
 cycle=models.OneToOneField(Cycle,on_delete=models.PROTECT,null=True,blank=True)
 start=models.DateField()
 end=models.DateField()
 active=models.BooleanField(default=False)
 advance_exception=models.TextField(blank=True)
 def __str__(self): return f'{self.proposal.company} · {self.start}'
class Invoice(models.Model):
 subscription=models.ForeignKey(Subscription,on_delete=models.PROTECT)
 label=models.CharField(max_length=80)
 required_before_work=models.BooleanField(default=False)
 amount=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal('0'))])
 due=models.DateField()
 created=models.DateTimeField(auto_now_add=True)
 @property
 def paid(self): return sum((p.amount for p in self.payments.filter(verified=True)),Decimal('0'))
 @property
 def outstanding(self): return self.amount-self.paid
 @property
 def overdue(self):
  from django.utils import timezone
  return self.due<timezone.localdate() and self.outstanding>0
 def __str__(self): return f'Invoice {self.pk} · {self.label}'
class Payment(models.Model):
 rejected=models.BooleanField(default=False,editable=False)
 class Meta:
  constraints=[
   models.CheckConstraint(condition=~models.Q(verified=True,rejected=True),name='payment_one_decision'),
   models.UniqueConstraint(models.functions.Lower('reference'),condition=models.Q(rejected=False),name='unique_live_receipt_reference'),
  ]
 invoice=models.ForeignKey(Invoice,on_delete=models.PROTECT,related_name='payments')
 amount=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal('0'))])
 reference=models.CharField(max_length=180)
 received=models.DateField()
 verified=models.BooleanField(default=False)
 verified_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True)
class Campaign(models.Model):
 company=models.ForeignKey(Company,on_delete=models.PROTECT)
 manager=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
 platform=models.CharField(max_length=80)
 name=models.CharField(max_length=120)
 objective=models.CharField(max_length=120)
 planned_budget=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal('0'))])
 reported_spend=models.DecimalField(max_digits=12,decimal_places=2,default=0)
 status=models.CharField(max_length=40,default='Planned')
 start=models.DateField()
 end=models.DateField()
 impressions=models.PositiveIntegerField(default=0)
 clicks=models.PositiveIntegerField(default=0)
 leads=models.PositiveIntegerField(default=0)
 conversions=models.PositiveIntegerField(default=0)
 @property
 def cost_per_lead(self): return self.reported_spend/self.leads if self.leads else None
class Department(models.Model):
 name=models.CharField(max_length=100,unique=True)
 members=models.ManyToManyField(settings.AUTH_USER_MODEL,blank=True)
 def __str__(self): return self.name
class Setting(models.Model):
 key=models.CharField(max_length=100,unique=True)
 value=models.JSONField(default=dict)
 enabled=models.BooleanField(default=False)
class Placement(models.Model):
 deliverable=models.ForeignKey('core.Deliverable',on_delete=models.PROTECT,related_name='placements')
 platform=models.CharField(max_length=100)
 url=models.URLField()
 class Meta: constraints=[models.UniqueConstraint(fields=['deliverable','platform'],name='unique_placement')]

class InstalmentRule(models.Model):
 version=models.ForeignKey(PackageVersion,on_delete=models.PROTECT,related_name='instalment_rules')
 label=models.CharField(max_length=80)
 percent=models.DecimalField(max_digits=5,decimal_places=2,validators=[MinValueValidator(0),MaxValueValidator(100)])
 days_from_start=models.IntegerField(default=0)
 required_before_work=models.BooleanField(default=False)
 position=models.PositiveIntegerField(default=0)
 class Meta:
  ordering=['position','pk']
 def clean(self):
  if self.version_id and Proposal.objects.filter(version_id=self.version_id,accepted_at__isnull=False).exists():
   raise ValidationError('Create a new package version to change an accepted payment schedule.')
 def save(self,*args,**kwargs):
  self.clean()
  return super().save(*args,**kwargs)
 def delete(self,*args,**kwargs):
  self.clean()
  return super().delete(*args,**kwargs)

class CycleQuota(models.Model):
 cycle=models.ForeignKey(Cycle,on_delete=models.PROTECT,related_name='quotas')
 category=models.CharField(max_length=120)
 contracted=models.PositiveIntegerField()
 basis=models.CharField(max_length=20,choices=[('completed','Completed'),('published','Published')],default='completed')
 class Meta:
  constraints=[models.UniqueConstraint(fields=['cycle','category'],name='one_quota_per_category_cycle')]
 @property
 def consumed(self):
  # Standard production is recorded on Deliverable. Never join placements,
  # which multiply a single edit by the number of social platforms.
  if self.category in ('Reel', 'Graphic'):
   production = self.cycle.deliverable_set.filter(kind=self.category)
   if production.exists():
    if self.basis == 'published':
     return production.filter(status='Published').count()
    return production.filter(edits_complete=True).count()
  # Preserve historical cycles tracked with service items alone.
  if self.basis == 'published':
   return self.items.filter(status='Published').count()
  return self.items.filter(status__in=['Completed', 'Published']).count()
 @property
 def remaining(self): return max(0,self.contracted-self.consumed)

class QuotaItem(models.Model):
 quota=models.ForeignKey(CycleQuota,on_delete=models.PROTECT,related_name='items')
 title=models.CharField(max_length=180)
 assignee=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,null=True,blank=True)
 due=models.DateField()
 status=models.CharField(max_length=30,choices=[(s,s) for s in ['Draft','In Production','Internal Review','Client Review','Changes Requested','Approved','Scheduled','Completed','Published']],default='Draft')
 link=models.URLField(blank=True)
