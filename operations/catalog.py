"""BRD catalog master: item -> existing Product (SKU) -> reference manufacturing batch.
No stock or financial postings. All writes use the pilot's serialized transaction lock.
"""
from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers as s
from .models import CatalogTerm,Item,Product,SKUBatch,TERM_TYPES,UNIT_TYPES
from . import services as svc
from .domain import price,scaled

ITEM_TERMS={'category':'CATEGORY','subcategory':'SUBCATEGORY','classification':'CLASSIFICATION','sales_category':'SALES_CATEGORY','grade':'GRADE','item_type':'ITEM_TYPE'}
SKU_TERMS={'pack':'PACK','manufacturer':'MANUFACTURER','brand':'BRAND','sub_brand':'SUB_BRAND'}
PRICE_FIELDS=('mrp2','mrp3','employee_mrp','base_rate','factory_price','min_sales_gross')
def txt(n):return s.CharField(max_length=n,allow_blank=True,default='')
def code(n):return s.RegexField(r'\A[A-Za-z0-9][A-Za-z0-9_-]*\Z',max_length=n)
def term(required=False):return s.IntegerField(min_value=1,required=required,allow_null=not required,**({} if required else {'default':None}))
def days():return s.IntegerField(min_value=1,max_value=3650,allow_null=True,default=None)
def dec_ratio():return s.DecimalField(max_digits=12,decimal_places=6,min_value=Decimal('0.000001'),default=Decimal(1))
def money():return s.DecimalField(max_digits=9,decimal_places=2,min_value=Decimal(0),max_value=Decimal(1000000),allow_null=True,default=None)
class TermInput(s.Serializer):
    kind=s.ChoiceField(choices=TERM_TYPES)
    name=s.CharField(max_length=100)

class ItemInput(s.Serializer):
    code=code(32);name=s.CharField(max_length=100);alias=txt(100)
    base_uom=s.ChoiceField(choices=UNIT_TYPES[:2]);disperse_uom=s.ChoiceField(choices=UNIT_TYPES)
    category=term(True);subcategory=term();classification=term();sales_category=term();grade=term();item_type=term()
    hsn=txt(12);commodity=txt(100);iso_reference=txt(100);hsn_description=txt(250);text_reference=txt(150);note=txt(500)
    reorder_level=s.DecimalField(max_digits=14,decimal_places=3,min_value=Decimal(0),default=Decimal(0))
    active=s.BooleanField(default=True)
class SKUInput(s.Serializer):
    sku=code(32);item=code(32);name=s.CharField(max_length=100)
    uom=s.ChoiceField(choices=UNIT_TYPES[:2]);retail_uom=s.ChoiceField(choices=UNIT_TYPES)
    item_ratio=dec_ratio();retail_ratio=dec_ratio()
    pack=term();manufacturer=term();brand=term();sub_brand=term()
    print_name=txt(100);description=txt(500);legacy_code=txt(40);barcode=txt(64)
    expiry_days=days();old_days=days();reverify_days=days()
    weight_grams=s.IntegerField(min_value=1,max_value=100000000,allow_null=True,default=None)
    rack=txt(100);ingredients=txt(1000)
    sample_only=s.BooleanField(default=False);price_list_active=s.BooleanField(default=True);omit_bill_print=s.BooleanField(default=False);allow_zero_rate=s.BooleanField(default=False)
    active=s.BooleanField(default=True)
    unit_price=s.DecimalField(max_digits=9,decimal_places=2,min_value=Decimal('0.01'),max_value=Decimal(1000000))
    mrp2=money();mrp3=money();employee_mrp=money();base_rate=money();factory_price=money();min_sales_gross=money()
class BatchInput(s.Serializer):
    sku=code(32);manufactured_on=s.DateField();max_sales_on=s.DateField(allow_null=True,default=None)
    allow_loose_sales=s.BooleanField(default=False);note=txt(250)

def category_for(name):
    return CatalogTerm.objects.filter(kind='CATEGORY',name__iexact=name).first() or CatalogTerm.objects.create(kind='CATEGORY',name=name)
def legacy_item(sku,name,category,uom):
    if Item.objects.filter(pk=sku).exists():raise svc.Conflict('Item code already exists. Use the catalog master.')
    return Item.objects.create(code=sku,name=name,base_uom=uom,disperse_uom=uom,category=category_for(category))

def validate_terms(data,mapping):
    for field,kind in mapping.items():
        id=data.pop(field)
        if id is not None and not CatalogTerm.objects.filter(pk=id,kind=kind,active=True).exists():
            raise ValueError(f'Choose a valid {kind.lower().replace("_"," ")}.')
        data[field+'_id']=id

def master(user):
    svc.admin(user)
    # Keep Django field names explicit; prices stay integer paise over the transport.
    return {'terms':list(CatalogTerm.objects.order_by('kind','name').values()),
            'items':list(Item.objects.order_by('code').values()),
            'skus':list(Product.objects.order_by('sku').values()),
            'batches':list(SKUBatch.objects.order_by('-manufactured_on','code').values()),
            'choices':{'term_types':TERM_TYPES,'units':UNIT_TYPES}}
@transaction.atomic
def save_term(user,data):
    svc.admin(user);svc.lock_pilot()
    if CatalogTerm.objects.filter(kind=data['kind'],name__iexact=data['name']).exists():raise svc.Conflict('That master value already exists.')
    obj=CatalogTerm.objects.create(**data)
    svc.log(user['username'],'catalog_term_created',f'{obj.kind} #{obj.pk}')
    return {'id':obj.pk}
@transaction.atomic
def save_item(user,data,identity=None):
    svc.admin(user);svc.lock_pilot();d=dict(data);d['code']=d['code'].upper()
    validate_terms(d,ITEM_TERMS)
    if d['base_uom']=='PCS' and d['disperse_uom']!='PCS' or d['base_uom']=='KG' and d['disperse_uom'] not in ('KG','G'):
        raise ValueError('Disperse unit must be compatible with the base unit.')
    if d['base_uom']=='PCS' and d['reorder_level']!=d['reorder_level'].to_integral_value():raise ValueError('Piece reorder levels must be whole numbers.')
    if d['hsn'] and (not d['hsn'].isascii() or not d['hsn'].isdigit()):raise ValueError('HSN reference must contain digits.')
    obj=Item.objects.filter(pk=identity).first() if identity is not None else None
    if identity is not None and obj is None:raise svc.Missing('Item not found.')
    if obj:
        if obj.code!=d['code'] or obj.base_uom!=d['base_uom']:raise svc.Conflict('Item code and base unit are permanent.')
        if not d['active'] and obj.skus.filter(active=True).exists():raise svc.Conflict('Archive active SKUs before the item.')
        for k,v in d.items():
            if k!='code':setattr(obj,k,v)
        obj.save()
        # Existing pilot display category is a compatibility field, not a second master.
        obj.skus.update(category=obj.category.name)
    else:
        if Item.objects.filter(pk=d['code']).exists():raise svc.Conflict('Item code already exists.')
        obj=Item.objects.create(**d)
    svc.log(user['username'],'item_saved',f'Item {obj.code}')
    return {'id':obj.pk}
@transaction.atomic
def save_sku(user,data,identity=None):
    svc.admin(user);svc.lock_pilot();d=dict(data);d['sku']=d['sku'].upper()
    item=Item.objects.filter(pk=d.pop('item').upper()).select_related('category').first()
    if not item:raise svc.Missing('Item not found.')
    if d['active'] and not item.active:raise svc.Conflict('Activate the parent item first.')
    validate_terms(d,SKU_TERMS)
    if d['old_days'] is not None and (d['expiry_days'] is None or d['old_days']>=d['expiry_days']):raise ValueError('Old days must be less than expiry days.')
    # Ratio = item base units in one full SKU unit; retail ratio = retail units in one full SKU unit.
    if item.base_uom=='PCS' and (d['uom']!='PCS' or d['item_ratio']!=d['item_ratio'].to_integral_value()):raise ValueError('Piece items require a whole-piece SKU ratio.')
    if item.base_uom=='KG' and d['uom']=='KG' and d['item_ratio']!=1:raise ValueError('A kilogram SKU of a kilogram item must have ratio 1.')
    if d['uom']=='KG' and (d['retail_uom'] not in ('KG','G') or d['retail_ratio']!=(1000 if d['retail_uom']=='G' else 1)):raise ValueError('KG retail ratio must be 1 KG or 1000 G.')
    if d['uom']=='PCS' and (d['retail_uom']!='PCS' or d['retail_ratio']!=d['retail_ratio'].to_integral_value()):raise ValueError('Piece SKU retail units must be whole pieces.')
    d['barcode']=d['barcode'].strip()
    d['unit_price']=price(d['unit_price'])
    for k in PRICE_FIELDS:
        if d[k] is not None:d[k]=scaled(d[k],100,k)
    if d['barcode'] and Product.objects.filter(barcode=d['barcode']).exclude(pk=identity).exists():raise svc.Conflict('Barcode already assigned.')
    obj=Product.objects.filter(pk=identity).first() if identity is not None else None
    if identity is not None and obj is None:raise svc.Missing('SKU not found.')
    if obj:
        if obj.sku!=d['sku'] or obj.item_id!=item.pk or obj.uom!=d['uom']:raise svc.Conflict('SKU code, item and full unit are permanent.')
        if obj.pilot_enabled:
            if d['sample_only'] or d['allow_zero_rate'] or d['omit_bill_print'] or d['item_ratio']!=1 or d['retail_uom']!=obj.retail_uom or d['retail_ratio']!=1:raise svc.Conflict('Existing pilot SKUs retain operational unit and billing restrictions.')
        if obj.batches.exists() and any(getattr(obj,k)!=d[k] for k in ('item_ratio','retail_ratio','retail_uom')):raise svc.Conflict('Conversion ratios are locked after batch registration.')
    else:
        if len(d['sku'])>20 or len(d['name'])>75:raise ValueError('New SKUs allow 20-character codes and 75-character names (BRD).')
        if Product.objects.filter(pk=d['sku']).exists():raise svc.Conflict('SKU already exists.')
    d['item']=item;d['category']=item.category.name
    if obj:
        for k,v in d.items():
            if k!='sku':setattr(obj,k,v)
        obj.save()
    else:obj=Product.objects.create(**d)
    svc.log(user['username'],'sku_saved',f'SKU {obj.sku}')
    return {'id':obj.pk}
@transaction.atomic
def create_batch(user,data):
    svc.admin(user);svc.lock_pilot();d=dict(data)
    p=Product.objects.filter(pk=d.pop('sku').upper(),active=True,item__active=True).first()
    if not p:raise svc.Missing('Choose an active SKU.')
    mfg=d['manufactured_on']
    if mfg>timezone.localdate():raise ValueError('Manufacturing date cannot be in the future.')
    exp=mfg+timedelta(days=p.expiry_days) if p.expiry_days else None
    old=mfg+timedelta(days=p.old_days) if p.old_days else None
    limit=d['max_sales_on']
    if limit and (limit<mfg or exp and limit>exp):raise ValueError('Maximum sales date must be between manufacture and expiry (if applicable).')
    if not limit:limit=exp
    batch_code=f'{p.sku}{"ABCDEFGHIJKL"[mfg.month-1]}{mfg.year%100:02d}{mfg.day:02d}'
    if SKUBatch.objects.filter(code=batch_code).exists():raise svc.Conflict('A batch already has that generated code. Same-day collision policy requires approval.')
    d.update(product=p,code=batch_code,expiry_days=p.expiry_days,old_days=p.old_days,expires_on=exp,old_on=old,max_sales_on=limit,mrp1=p.unit_price,mrp2=p.mrp2,mrp3=p.mrp3,employee_mrp=p.employee_mrp,base_rate=p.base_rate,min_sales_gross=p.min_sales_gross)
    obj=SKUBatch.objects.create(**d)
    svc.log(user['username'],'batch_registered',f'Batch {obj.code} (reference only)')
    return {'id':obj.pk,'code':obj.code}
