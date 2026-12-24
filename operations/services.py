from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.core.exceptions import ValidationError,PermissionDenied
from core.models import Cycle,Audit
from .models import Invoice,Subscription,CycleQuota
@transaction.atomic
def generate_invoices(subscription,actor):
 if not actor.is_superuser: raise PermissionDenied
 s=Subscription.objects.select_for_update().get(pk=subscription.pk)
 if s.invoice_set.exists(): return
 p=s.proposal;v=p.version
 if not p.accepted_at: raise ValidationError('Accept the agreement before generating invoices.')
 snapshot=p.contract_snapshot
 if not snapshot: raise ValidationError('Review the signed agreement snapshot before billing.')
 rules=snapshot.get('instalments') or [{'label':'Advance','percent':snapshot['advance_percent'],'days_from_start':0,'required_before_work':True},{'label':'Balance','percent':str(Decimal('100')-Decimal(snapshot['advance_percent'])),'days_from_start':snapshot['balance_days'],'required_before_work':False}]
 if sum((Decimal(str(rule['percent'])) for rule in rules),Decimal('0'))!=100 or not any(rule['required_before_work'] for rule in rules):
  raise ValidationError('Instalments must total 100% and include a required advance.')
 rate = Decimal(str(snapshot['tax_percent']))
 if rate < 0 or any(not 0 <= Decimal(str(rule['percent'])) <= 100 for rule in rules):
  raise ValidationError('Check the GST rate and instalment percentages before billing.')
 total=(Decimal(snapshot['price'])*(1+rate/100)).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
 remainder=total
 for index,rule in enumerate(rules):
  amount=(total*Decimal(str(rule['percent']))/100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP) if index<len(rules)-1 else remainder
  if amount < 0 or amount > remainder or amount >= Decimal('10000000000'):
   raise ValidationError('Check the invoice amounts. This schedule cannot be recorded to two decimal places.')
  try:
   due=s.start+timedelta(days=int(rule['days_from_start']))
  except OverflowError as exc:
   raise ValidationError('The payment due date is out of range. Check the service start and payment schedule.') from exc
  remainder-=amount
  Invoice.objects.create(subscription=s,label=rule['label'],amount=amount,due=due,required_before_work=rule['required_before_work'])
 Audit.objects.create(actor=actor,action=f'Generated invoices for subscription {s.pk}')
@transaction.atomic
def activate(subscription,actor):
 if not actor.is_superuser: raise PermissionDenied
 s=Subscription.objects.select_for_update().select_related('proposal__version').get(pk=subscription.pk)
 if s.active: return s
 if s.proposal.company.archived: raise ValidationError('Restore this client before activating service.')
 if not s.proposal.contract_snapshot: raise ValidationError('Review the signed agreement snapshot before activation.')
 if not s.proposal.accepted_at: raise ValidationError('Record agreement acceptance first.')
 if s.end<s.start: raise ValidationError('End date must follow start date.')
 advance=s.invoice_set.filter(required_before_work=True)
 if not s.advance_exception.strip() and (not advance.exists() or any(i.outstanding>0 for i in advance)): raise ValidationError('Verify advance payment or record an authorized exception.')
 v=s.proposal.contract_snapshot
 s.cycle=Cycle.objects.create(company=s.proposal.company,plan=v['package'],fee=Decimal(v['price']),reels=v['reels'],graphics=v['graphics'],platforms=v['platforms'],start=s.start,end=s.end,quota_basis='edits',inclusions=v['scope'])
 s.active=True;s.save()
 for category,quantity in [('Reel',v['reels']),('Graphic',v['graphics'])]:
  CycleQuota.objects.create(cycle=s.cycle,category=category,contracted=quantity)
 for line in v.get('services',[]):
  if not line.get('optional') and line.get('quantity',0) and line['name'] not in ['Reel','Graphic']:
   CycleQuota.objects.get_or_create(cycle=s.cycle,category=line['name'][:120],defaults={'contracted':line['quantity']})
 Audit.objects.create(actor=actor,action=f'Activated subscription {s.pk}; exception: {s.advance_exception or "none"}')
 return s

@transaction.atomic
def copy_package(source,actor,new_version=False):
 from .models import Package,PackageVersion,PackageService
 if not actor.is_superuser: raise PermissionDenied
 source=Package.objects.select_for_update().get(pk=source.pk)
 current=source.current
 if new_version:
  target=source
 else:
  target=Package.objects.create(name=source.name+' copy',description=source.description,audience=source.audience,promotional=source.promotional,industry=source.industry,published=False)
 if current:
  data={f.name:getattr(current,f.name) for f in current._meta.fields if f.name not in ['id','package','number']}
  version=PackageVersion.objects.create(package=target,number=current.number+1 if new_version else 1,**data)
  for line in current.packageservice_set.all():
   PackageService.objects.create(version=version,service=line.service,quantity=line.quantity,recurrence=line.recurrence,optional=line.optional,price=line.price)
 Audit.objects.create(actor=actor,action=f'Copied package {source.pk} to {target.pk}; new version={new_version}')
 return target

@transaction.atomic
def create_proposal_for_enquiry(enquiry,actor):
 from core.models import Company
 from .models import Proposal
 if not actor.is_superuser:raise PermissionDenied
 from core.models import Enquiry
 enquiry=Enquiry.objects.select_for_update().get(pk=enquiry.pk)
 if Proposal.objects.filter(enquiry=enquiry).exists():return Proposal.objects.get(enquiry=enquiry)
 package=enquiry.selected_package
 if not package or not package.published or package.archived or not package.current:
  raise ValidationError('Select a published package before preparing a proposal.')
 version=package.current
 if enquiry.company_id:
  company=Company.objects.select_for_update().get(pk=enquiry.company_id)
  if company.archived:raise ValidationError('Restore this client before preparing a proposal.')
 else:
  company=Company.objects.create(name=enquiry.business or enquiry.name,contact=enquiry.email)
 proposal=Proposal.objects.create(enquiry=enquiry,company=company,version=version,owner=actor,negotiated_price=version.price,scope=version.inclusions,terms=version.terms)
 Audit.objects.create(actor=actor,action=f'Prepared proposal {proposal.pk} for enquiry {enquiry.pk}')
 return proposal
