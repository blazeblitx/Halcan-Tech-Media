from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator

from .offerings import CHOICES as SERVICE_CHOICES

class Company(models.Model):
 is_demo=models.BooleanField(default=False,editable=False)
 archived=models.BooleanField(default=False)
 name=models.CharField(max_length=120)
 contact=models.EmailField()
 manager=models.CharField(max_length=120,blank=True)
 billing=models.CharField(max_length=80,default='70% upfront due')
 internal_notes=models.TextField(blank=True)
 update=models.TextField(blank=True)
 def __str__(self): return self.name
class Profile(models.Model):
 approval_pending=models.BooleanField(default=False)
 user=models.OneToOneField(User,on_delete=models.CASCADE)
 company=models.ForeignKey(Company,null=True,blank=True,on_delete=models.PROTECT)
 sales=models.BooleanField(default=False)
 delivery=models.BooleanField(default=False)
class Cycle(models.Model):
 company=models.ForeignKey(Company,on_delete=models.CASCADE)
 plan=models.CharField(max_length=60)
 fee=models.DecimalField(max_digits=12,decimal_places=2)
 reels=models.PositiveIntegerField()
 graphics=models.PositiveIntegerField()
 platforms=models.CharField(max_length=20)
 start=models.DateField()
 end=models.DateField()
 quota_basis=models.CharField(max_length=20,choices=[('published','Published'),('edits','Edits completed')],default='published')
 inclusions=models.TextField(blank=True)
 def __str__(self): return f'{self.company} · {self.plan} · {self.start}'
class Deliverable(models.Model):
 STATUSES=[(s,s) for s in ['Draft','In Review','Changes Requested','Approved','Scheduled','Published']]
 cycle=models.ForeignKey(Cycle,on_delete=models.CASCADE)
 title=models.CharField(max_length=180)
 kind=models.CharField(max_length=20,choices=[('Reel','Reel'),('Graphic','Graphic')])
 platform=models.CharField(max_length=100)
 assignee=models.ForeignKey(User,on_delete=models.PROTECT)
 due=models.DateField()
 priority=models.CharField(max_length=20,default='Normal')
 status=models.CharField(max_length=30,choices=STATUSES,default='Draft')
 review_url=models.URLField(blank=True)
 published_url=models.URLField(blank=True)
 edits_complete=models.BooleanField(default=False)
 comment=models.TextField(blank=True)
 internal_notes=models.TextField(blank=True)
class ProspectDetails(models.Model):
 phone=models.CharField(max_length=40,blank=True)
 budget=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(0)],null=True,blank=True)
 priority=models.CharField(max_length=12,choices=[('Low','Low'),('Normal','Normal'),('High','High')],blank=True)
 last_contacted=models.DateField(null=True,blank=True)
 next_action=models.CharField(max_length=240,blank=True)
 decision_maker=models.CharField(max_length=120,blank=True)
 target_start=models.DateField(null=True,blank=True)
 class Meta:
  abstract=True

class Lead(ProspectDetails):
 owner=models.ForeignKey(User,on_delete=models.PROTECT)
 name=models.CharField(max_length=120)
 notes=models.TextField(blank=True)
 followup=models.DateField()
 progress=models.CharField(max_length=60,default='New')
 business=models.CharField(max_length=120,blank=True)
 email=models.EmailField(blank=True)
 website=models.URLField(blank=True)
 service=models.CharField(max_length=40,blank=True,choices=SERVICE_CHOICES)
 source=models.CharField(max_length=30,blank=True,choices=[(x,x) for x in ('Cold call','Referral','Social media','Email','Event','Other')])
class Activity(models.Model):
 clients_called=models.PositiveIntegerField(null=True,blank=True)
 owner=models.ForeignKey(User,on_delete=models.PROTECT)
 date=models.DateField()
 calls=models.PositiveIntegerField()
 reached=models.PositiveIntegerField()
 leads=models.PositiveIntegerField()
 notes=models.TextField(blank=True)
class Enquiry(ProspectDetails):
 service=models.CharField(max_length=40,blank=True,choices=SERVICE_CHOICES)
 # Only set from an authenticated client profile, never matched by email.
 company=models.ForeignKey(Company,null=True,blank=True,on_delete=models.PROTECT)
 name=models.CharField(max_length=120)
 email=models.EmailField()
 brief=models.TextField()
 created=models.DateTimeField(auto_now_add=True)
 status=models.CharField(max_length=30,default='New')
 selected_package=models.ForeignKey('operations.Package',null=True,blank=True,on_delete=models.SET_NULL)
 business=models.CharField(max_length=120,blank=True)
 assigned_to=models.ForeignKey(User,null=True,blank=True,on_delete=models.SET_NULL)
 followup=models.DateField(null=True,blank=True)
 consultation_notes=models.TextField(blank=True)
class Invite(models.Model):
 email=models.EmailField()
 digest=models.CharField(max_length=64,unique=True)
 expires=models.DateTimeField()
 used=models.BooleanField(default=False)
 admin=models.BooleanField(default=False)
 sales=models.BooleanField(default=False)
 delivery=models.BooleanField(default=False)
 company=models.ForeignKey(Company,null=True,blank=True,on_delete=models.PROTECT)
class Audit(models.Model):
 actor=models.ForeignKey(User,null=True,on_delete=models.SET_NULL)
 action=models.TextField()
 created=models.DateTimeField(auto_now_add=True)
