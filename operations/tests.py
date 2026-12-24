from django.test import TestCase
from django.core.management import call_command
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.exceptions import ValidationError
from datetime import timedelta
from decimal import Decimal
from core.models import Company
from .models import *
from .services import *
class BillingTests(TestCase):
 def setUp(self):
  call_command('seed_official');self.admin=User.objects.create_superuser('founder','founder@example.test','testpassword')
  c=Company.objects.create(name='Fictional company',contact='test@example.test');v=Package.objects.get(name='Growth').current
  p=Proposal.objects.create(company=c,version=v,owner=self.admin,negotiated_price=v.price,scope=v.inclusions,terms=v.terms,accepted_at=timezone.now())
  self.s=Subscription.objects.create(proposal=p,start=timezone.localdate(),end=timezone.localdate()+timedelta(days=30))
 def test_advance_gate_and_snapshot(self):
  generate_invoices(self.s,self.admin);generate_invoices(self.s,self.admin)
  self.assertEqual(Invoice.objects.count(),2)
  with self.assertRaises(ValidationError):activate(self.s,self.admin)
  i=Invoice.objects.get(label='Advance');self.assertEqual(i.amount,Decimal('17150'))
  Payment.objects.create(invoice=i,amount=Decimal('17150'),reference='fictional',received=timezone.localdate(),verified=True,verified_by=self.admin)
  s=activate(self.s,self.admin);self.assertTrue(s.active);self.assertEqual(s.cycle.reels,15)
  v=s.proposal.version;v.pk=None;v.number=2;v.price=99999;v.reels=99;v.save()
  s.cycle.refresh_from_db();self.assertEqual(s.cycle.reels,15);self.assertEqual(s.cycle.fee,24500)
 def test_decimal_and_public_catalogue(self):
  self.assertEqual(Package.objects.get(name='Starter').current.advance,Decimal('10149.30'))
  self.assertContains(self.client.get('/plans/'),'Meta Ads campaign setup and management')
  p=Package.objects.get(name='Growth');p.published=False;p.save();self.assertNotContains(self.client.get('/plans/'),'Meta Ads campaign setup and management')
 def test_accepted_agreement_is_locked(self):
  p=self.s.proposal;p.negotiated_price=Decimal('1')
  with self.assertRaises(ValidationError):p.save()
  v=p.version;v.reels=100
  with self.assertRaises(ValidationError):v.save()
 def test_duplicate_copies_services_and_custom_snapshot(self):
  from .services import copy_package
  source=Package.objects.get(name='Starter');v=source.current
  service=Service.objects.create(name='Custom consultation',category='Consultation')
  PackageService.objects.create(version=v,service=service,quantity=2,optional=True,recurrence='once',price=500)
  target=copy_package(source,self.admin)
  self.assertFalse(target.published);self.assertEqual(target.current.packageservice_set.get().quantity,2)
  copy_package(source,self.admin,new_version=True)
  self.assertEqual(source.current.number,2)
  p=Proposal.objects.create(company=self.s.proposal.company,version=target.current,owner=self.admin,negotiated_price=10000,discount_reason='Founder-approved demonstration discount',scope='Custom scope',terms=v.terms,custom_reels=7,custom_services=[{'name':'Consultation','quantity':3}],accepted_at=timezone.now())
  self.assertEqual(p.contract_snapshot['reels'],7)
  self.assertEqual(p.contract_snapshot['services'][0]['quantity'],3)
  with self.assertRaises(ValidationError):PackageService.objects.create(version=target.current,service=service)
 def test_custom_instalments_partial_payment_and_activation(self):
  from .models import InstalmentRule
  from .services import copy_package
  source=copy_package(self.s.proposal.version.package,self.admin)
  v=source.current
  p=Proposal.objects.create(company=self.s.proposal.company,version=v,owner=self.admin,negotiated_price=v.price,scope=v.inclusions,terms=v.terms)
  InstalmentRule.objects.create(version=v,label='Booking',percent=Decimal('50'),required_before_work=True,position=0)
  InstalmentRule.objects.create(version=v,label='Milestone',percent=Decimal('25'),days_from_start=10,position=1)
  InstalmentRule.objects.create(version=v,label='Final',percent=Decimal('25'),days_from_start=30,position=2)
  p.accepted_at=timezone.now();p.save()
  self.s.proposal=p;self.s.save()
  generate_invoices(self.s,self.admin)
  booking=Invoice.objects.get(label='Booking');self.assertEqual(booking.amount,Decimal('12250.00'))
  self.assertEqual(Invoice.objects.get(label='Final').due,self.s.start+timedelta(days=30))
  Payment.objects.create(invoice=booking,amount=Decimal('5000'),reference='fictional part',received=self.s.start,verified=True,verified_by=self.admin)
  self.assertEqual(booking.outstanding,Decimal('7250.00'))
  with self.assertRaises(ValidationError):activate(self.s,self.admin)
  Payment.objects.create(invoice=booking,amount=Decimal('7250'),reference='fictional balance',received=self.s.start,verified=True,verified_by=self.admin)
  s=activate(self.s,self.admin);self.assertTrue(s.active);self.assertEqual(s.cycle.quotas.get(category='Reel').contracted,15)
  with self.assertRaises(ValidationError):InstalmentRule.objects.create(version=v,label='Late',percent=1)
