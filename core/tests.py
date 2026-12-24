from django.test import TestCase,Client
from django.core.management import call_command
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
import hashlib
from .models import *
class WorkflowTests(TestCase):
 def setUp(self): call_command('seed_demo');self.client.force_login(User.objects.get(username='client@example.test'))
 def as_user(self,name):
  c=Client();c.force_login(User.objects.get(username=name+'@example.test'));return c
 def test_publish_schedule_crosspost(self):
  c=Cycle.objects.first();d=Deliverable.objects.filter(status='Draft',kind='Reel').first();editor=self.as_user('editor')
  self.assertEqual(Deliverable.objects.filter(cycle=c,status='Published',kind='Reel').count(),9)
  editor.post(f'/work/{d.pk}/',{'status':'Scheduled','published_url':'','review_url':''})
  self.assertEqual(self.client.get('/workspace/').context['cards'][0]['reels'],9)
  editor.post(f'/work/{d.pk}/',{'status':'Published','published_url':'https://example.test/post','review_url':''})
  d.refresh_from_db();d.platform='Instagram, Facebook';d.save()
  card=self.client.get('/workspace/').context['cards'][0];self.assertEqual((card['reels'],card['reels_left']),(10,5))
 def test_sales_isolation(self):
  sales=self.as_user('sales');sales.post('/edit/activity/',{'date':timezone.localdate(),'calls':20,'reached':8,'leads':2,'notes':'private sales note'})
  self.assertEqual(Activity.objects.count(),1)
  self.assertContains(sales.get('/workspace/'),'private sales note');self.assertContains(self.as_user('admin').get('/workspace/sales/'),'private sales note')
  self.assertNotContains(self.client.get('/workspace/'),'private sales note')
  self.assertEqual(self.as_user('editor').get('/edit/activity/1/').status_code,403)
 def test_isolation_revocation_last_admin(self):
  d=Deliverable.objects.first();self.assertEqual(self.as_user('other').get(f'/work/{d.pk}/').status_code,404)
  self.assertEqual(self.as_user('sales').post(f'/work/{d.pk}/',{'status':'Published'}).status_code,404)
  self.assertEqual(self.client.get('/invite/').status_code,403)
  admin=self.as_user('admin');u=User.objects.get(username='editor@example.test');editor=self.as_user('editor');admin.post(f'/accounts/{u.pk}/',{})
  self.assertEqual(editor.get('/workspace/').status_code,302)
  a=User.objects.get(username='admin@example.test');admin.post(f'/accounts/{a.pk}/',{});a.refresh_from_db();self.assertTrue(a.is_active and a.is_superuser)
 def test_approval_enquiry_views(self):
  d=Deliverable.objects.get(status='In Review');self.client.post(f'/work/{d.pk}/',{'decision':'Changes Requested','comment':'Please shorten the intro'});d.refresh_from_db();self.assertEqual(d.status,'Changes Requested')
  d.status='In Review';d.save();self.client.post(f'/work/{d.pk}/',{'decision':'Approved','comment':'Looks good'});d.refresh_from_db();self.assertEqual(d.status,'Approved')
  c=Client();self.assertEqual(c.post('/discuss/',{'name':'Demo','email':'demo@example.test','brief':'A film'}).status_code,302);self.assertEqual(Enquiry.objects.count(),1)
  for path in ['/','/services/','/plans/','/discuss/']:self.assertEqual(c.get(path).status_code,200)
  self.assertContains(self.as_user('admin').get('/admin/?filter=overdue'),'Northlight story 10');self.assertContains(self.as_user('admin').get('/admin/?filter=followup'),'Orchard')
 def test_invites_roles_expiry_single_use(self):
  for role in ['client','sales','delivery','admin']:
   token='token-'+role;kw={role:True} if role!='client' else {'company':Company.objects.first()}
   Invite.objects.create(email=role+'new@example.test',digest=hashlib.sha256(token.encode()).hexdigest(),expires=timezone.now()+timedelta(hours=1),**kw)
   c=Client();self.assertEqual(c.post('/accept/'+token+'/',{'password':'NewPassword!2026'}).status_code,302);self.assertEqual(c.get('/workspace/').status_code,302)
   self.assertFalse(User.objects.get(username=role+'new@example.test').is_active)
   self.assertEqual(Client().get('/accept/'+token+'/').status_code,404)
  Invite.objects.create(email='expired@example.test',digest=hashlib.sha256(b'expired').hexdigest(),expires=timezone.now()-timedelta(hours=1))
  self.assertEqual(Client().get('/accept/expired/').status_code,404)
 def test_csrf(self):
  self.assertEqual(Client(enforce_csrf_checks=True).post('/discuss/',{}).status_code,403)
 def test_selected_package_enquiry_assignment_and_service_scope(self):
  from operations.models import Package,CycleQuota,QuotaItem
  from django.utils import timezone
  p=Package.objects.get(name='Growth') if Package.objects.filter(name='Growth').exists() else None
  if not p:
   from django.core.management import call_command
   call_command('seed_official');p=Package.objects.get(name='Growth')
  visitor=Client();resp=visitor.post('/discuss/',{'name':'Lead','email':'lead@example.test','business':'Example Co','selected_package':p.pk,'brief':'Need reels'})
  self.assertEqual(resp.status_code,302)
  e=Enquiry.objects.get(email='lead@example.test');self.assertEqual(e.selected_package,p)
  sales=User.objects.get(username='sales@example.test');e.assigned_to=sales;e.save()
  self.assertContains(self.as_user('sales').get('/workspace/'),'Need reels')
  self.assertNotContains(self.as_user('editor').get('/workspace/'),'Need reels')
  c=Cycle.objects.first();quota=CycleQuota.objects.create(cycle=c,category='SEO activities',contracted=2)
  q=QuotaItem.objects.create(quota=quota,title='Local SEO audit',due=timezone.localdate(),assignee=User.objects.get(username='editor@example.test'),status='Client Review')
  self.assertEqual(self.as_user('sales').get(f'/service-work/{q.pk}/').status_code,404)
  self.assertEqual(self.as_user('other').get(f'/service-work/{q.pk}/').status_code,404)
  self.client.post(f'/service-work/{q.pk}/',{'decision':'Approved'});q.refresh_from_db();self.assertEqual(q.status,'Approved')
  self.as_user('editor').post(f'/service-work/{q.pk}/',{'status':'Published','due':timezone.localdate(),'assignee':q.assignee.pk,'link':'https://example.test/audit'})
  self.assertEqual(quota.remaining,1)
 def test_enquiry_proposal_requires_admin_and_is_idempotent(self):
  from operations.models import Package,Proposal
  from django.core.management import call_command
  call_command('seed_official')
  p=Package.objects.get(name='Growth')
  e=Enquiry.objects.create(name='Example',business='Fictional Bakery',email='fictional@example.test',brief='Content',selected_package=p)
  url=f'/enquiry/{e.pk}/proposal/'
  self.assertEqual(self.client.post(url).status_code,403)
  self.assertEqual(self.as_user('sales').post(url).status_code,403)
  admin=self.as_user('admin')
  self.assertEqual(admin.post(url).status_code,302)
  self.assertEqual(admin.post(url).status_code,302)
  self.assertEqual(Proposal.objects.filter(enquiry=e).count(),1)
  proposal=Proposal.objects.get(enquiry=e)
  self.assertEqual(proposal.company.name,'Fictional Bakery')
  self.assertIsNone(proposal.accepted_at)
