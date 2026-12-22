"""Organization master. Metadata only: no inventory posting or fiscal logic."""
from django.db import transaction
from rest_framework import serializers as s
from .models import Company,Branch,PhysicalStore,BRANCH_TYPES,OWNERSHIP_TYPES,STORE_TYPES
from . import services as svc

def code_field():
    return s.RegexField(r'\A[A-Za-z0-9][A-Za-z0-9_-]{0,15}\Z',max_length=16)
def field(length):
    return s.CharField(max_length=length,allow_blank=True,default='')
class CompanyInput(s.Serializer):
    code=code_field()
    name=s.CharField(max_length=100)
    legal_name=field(150)
    address=field(250)
    gstin=field(20)
    tan=field(20)
    active=s.BooleanField(default=True)
class BranchInput(s.Serializer):
    code=code_field()
    company=code_field()
    name=s.CharField(max_length=100)
    branch_type=s.ChoiceField(choices=BRANCH_TYPES,default='RETAIL')
    ownership=s.ChoiceField(choices=OWNERSHIP_TYPES,default='OWNED')
    zone=field(80)
    division=field(80)
    dispatch_priority=s.IntegerField(min_value=0,max_value=99999,default=0)
    city=field(100)
    address=field(250)
    contact=field(100)
    gstin=field(20)
    fssai=field(20)
    active=s.BooleanField(default=True)
class StoreInput(s.Serializer):
    code=code_field()
    branch=code_field()
    name=s.CharField(max_length=100)
    store_type=s.ChoiceField(choices=STORE_TYPES,default='MAIN')
    location=field(150)
    active=s.BooleanField(default=True)

def list_master(user):
    svc.admin(user)
    return {
        'companies':list(Company.objects.order_by('code').values()),
        'branches':list(Branch.objects.order_by('code').values()),
        'stores':list(PhysicalStore.objects.order_by('branch_id','code').values()),
        'choices':{'branch_type':BRANCH_TYPES,'ownership':OWNERSHIP_TYPES,'store_type':STORE_TYPES}
    }

@transaction.atomic
def save_master(user,kind,data,identity=None):
    svc.admin(user);svc.lock_pilot()
    # Internal primary keys and parent associations cannot change after create.
    data=dict(data)
    data['code']=data['code'].upper()
    for f in ('gstin','tan','fssai'):
        if f in data:data[f]=data[f].upper()
    model={'companies':Company,'branches':Branch,'stores':PhysicalStore}[kind]
    active=data['active']
    if kind=='branches':
        company=Company.objects.filter(pk=data.pop('company').upper()).first()
        if not company:raise svc.Missing('Company not found.')
        if active and not company.active:raise svc.Conflict('Activate the parent company first.')
        data['company_id']=company.pk
        scope=model.objects.filter(company=company)
        identity_scope=model.objects.all()
    elif kind=='stores':
        branch=Branch.objects.filter(pk=data.pop('branch').upper()).select_related('company').first()
        if not branch:raise svc.Missing('Branch not found.')
        if active and not (branch.active and branch.company.active):raise svc.Conflict('Activate the parent branch and company first.')
        data['branch_id']=branch.pk
        scope=model.objects.filter(branch=branch)
        identity_scope=scope
    else:scope=identity_scope=model.objects.all()
    prior=None
    if identity is not None:
        prior=model.objects.filter(pk=identity).first()
        if not prior:raise svc.Missing('Master record not found.')
        if prior.code!=data['code']:raise svc.Conflict('Master codes are permanent.')
        for key in ('company_id','branch_id'):
            if key in data and getattr(prior,key)!=data[key]:raise svc.Conflict('Parent association is permanent.')
        if not active:
            if kind=='companies' and prior.branches.filter(active=True).exists():
                raise svc.Conflict('Archive active child branches first.')
            if kind=='branches':
                if prior.pilot_enabled:raise svc.Conflict('Operational pilot branches cannot be archived in this release.')
                if prior.stores.filter(active=True).exists():raise svc.Conflict('Archive active child stores first.')
        if kind=='branches' and prior.pilot_enabled and (data['branch_type']!=prior.branch_type):
            raise svc.Conflict('An operational pilot branch type cannot be changed in this release.')
        identity_scope=identity_scope.exclude(pk=prior.pk)
        scope=scope.exclude(pk=prior.pk)
    if identity_scope.filter(code=data['code']).exists():raise svc.Conflict('Code already exists in this scope.')
    if scope.filter(name__iexact=data['name']).exists():raise svc.Conflict('Name already exists in this scope.')
    if prior is None:
        obj=model.objects.create(**data)
    else:
        for k,v in data.items():setattr(prior,k,v)
        prior.save(update_fields=[k for k in data if not (k=='code' and kind!='stores')]);obj=prior
    svc.log(user['username'],'organization_saved',f"{kind}: {obj.code} ({'active' if active else 'archived'}) {'created' if prior is None else 'updated'}.")
    return {'ok':True,'id':obj.pk}
