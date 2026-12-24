from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from core.models import *
class Command(BaseCommand):
 def handle(self,*args,**kwargs):
  if User.objects.exists(): self.stdout.write('Database already populated; no changes made.');return
  c=Company.objects.create(is_demo=True,name='Demo · Northlight Studio',contact='client@example.test',manager='Maya · account manager')
  other=Company.objects.create(is_demo=True,name='Demo · Cedar House',contact='cedar@example.test')
  for name,admin,sales,delivery,company in [('admin',True,False,False,None),('client',False,False,False,c),('sales',False,True,False,None),('editor',False,False,True,None),('other',False,False,False,other)]:
   u=User.objects.create_user(name+'@example.test',password='HalcanDemo!2026',is_superuser=admin,is_staff=admin,email=name+'@example.test');Profile.objects.create(user=u,company=company,sales=sales,delivery=delivery)
  today=timezone.localdate();cycle=Cycle.objects.create(company=c,plan='Growth',fee=24500,reels=15,graphics=12,platforms='2',start=today,end=today+timedelta(days=30),inclusions='15 reels / short-form edits; 12 graphic posts; 2 social platforms. Demo scope.')
  editor=User.objects.get(username='editor@example.test')
  for i in range(15): Deliverable.objects.create(cycle=cycle,title=f'Northlight story {i+1:02}',kind='Reel',platform='Instagram',assignee=editor,due=today-timedelta(days=1) if i==9 else today+timedelta(days=i),status='Published' if i<9 else 'In Review' if i==10 else 'Draft',published_url=f'https://example.test/reel/{i}' if i<9 else '',review_url='https://example.test/draft',edits_complete=i<9)
  for i in range(12): Deliverable.objects.create(cycle=cycle,title=f'Brand graphic {i+1:02}',kind='Graphic',platform='Instagram',assignee=editor,due=today+timedelta(days=i),status='Draft')
  Lead.objects.create(owner=User.objects.get(username='sales@example.test'),name='Demo · Orchard prospect',followup=today,notes='Discuss content scope.')
  self.stdout.write('Fictional demo seeded. Local passwords: HalcanDemo!2026')
