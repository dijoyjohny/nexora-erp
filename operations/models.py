from django.db import models
from django.conf import settings
from django.db.models import Q, F
from django.db.models.functions import Lower

class PilotControl(models.Model):
    """Singleton row used to serialize pilot write operations and setup."""
    id=models.PositiveSmallIntegerField(primary_key=True,default=1,editable=False)
    seeded=models.BooleanField(default=False)
    three_shop_seeded=models.BooleanField(default=False)
    class Meta:
        constraints=[models.CheckConstraint(condition=Q(id=1),name='singleton_control')]

BRANCH_TYPES=[(x,x.replace('_',' ').title()) for x in ('RETAIL','FACTORY','WAREHOUSE','AGENCY','VAN','OFFICE','OTHER')]
OWNERSHIP_TYPES=[(x,x.title()) for x in ('OWNED','FRANCHISE','LEASED','OTHER')]
STORE_TYPES=[(x,x.replace('_',' ').title()) for x in ('MAIN','RAW_MATERIAL','PACKAGING','FINISHED_GOODS','WIP','RETURN','DAMAGED','OTHER')]

class Company(models.Model):
    code=models.CharField(primary_key=True,max_length=16)
    name=models.CharField(max_length=100)
    legal_name=models.CharField(max_length=150,blank=True)
    address=models.CharField(max_length=250,blank=True)
    gstin=models.CharField(max_length=20,blank=True)
    tan=models.CharField(max_length=20,blank=True)
    active=models.BooleanField(default=True)
    def __str__(self):return self.name

class Branch(models.Model):
    code=models.CharField(primary_key=True,max_length=16)
    name=models.CharField(max_length=100)
    company=models.ForeignKey(Company,on_delete=models.PROTECT,related_name='branches')
    branch_type=models.CharField(max_length=20,choices=BRANCH_TYPES,default='RETAIL')
    ownership=models.CharField(max_length=16,choices=OWNERSHIP_TYPES,default='OWNED')
    zone=models.CharField(max_length=80,blank=True)
    division=models.CharField(max_length=80,blank=True)
    dispatch_priority=models.PositiveIntegerField(default=0)
    city=models.CharField(max_length=100,blank=True)
    address=models.CharField(max_length=250,blank=True)
    contact=models.CharField(max_length=100,blank=True)
    gstin=models.CharField(max_length=20,blank=True)
    fssai=models.CharField(max_length=20,blank=True)
    active=models.BooleanField(default=True)
    pilot_enabled=models.BooleanField(default=False,editable=False)
    def __str__(self):return self.name

class PhysicalStore(models.Model):
    branch=models.ForeignKey(Branch,on_delete=models.PROTECT,related_name='stores')
    code=models.CharField(max_length=16)
    name=models.CharField(max_length=100)
    store_type=models.CharField(max_length=24,choices=STORE_TYPES,default='MAIN')
    location=models.CharField(max_length=150,blank=True)
    active=models.BooleanField(default=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['branch','code'],name='unique_store_branch_code')]
    def __str__(self):return f'{self.branch_id}/{self.code}'

class Profile(models.Model):
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='erp_profile')
    role=models.CharField(max_length=10,choices=[('ADMIN','Administrator'),('CASHIER','Cashier')])
    branch=models.ForeignKey(Branch,null=True,blank=True,on_delete=models.PROTECT)
    class Meta:
        constraints=[models.CheckConstraint(condition=Q(role='ADMIN',branch__isnull=True)|Q(role='CASHIER',branch__isnull=False),name='valid_branch_role')]

TERM_TYPES=[(x,x.replace('_',' ').title()) for x in ('CATEGORY','SUBCATEGORY','CLASSIFICATION','SALES_CATEGORY','GRADE','ITEM_TYPE','PACK','MANUFACTURER','BRAND','SUB_BRAND')]
UNIT_TYPES=[('PCS','Pieces'),('KG','Kilograms'),('G','Grams')]

class CatalogTerm(models.Model):
    kind=models.CharField(max_length=24,choices=TERM_TYPES)
    name=models.CharField(max_length=100)
    active=models.BooleanField(default=True)
    class Meta:
        constraints=[models.UniqueConstraint(F('kind'),Lower('name'),name='unique_catalog_term_name')]
    def __str__(self):return self.name

class Item(models.Model):
    code=models.CharField(primary_key=True,max_length=32)
    name=models.CharField(max_length=100)
    alias=models.CharField(max_length=100,blank=True)
    base_uom=models.CharField(max_length=3,choices=UNIT_TYPES[:2])
    disperse_uom=models.CharField(max_length=3,choices=UNIT_TYPES)
    category=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+')
    subcategory=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    classification=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    sales_category=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    grade=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    item_type=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    hsn=models.CharField(max_length=12,blank=True)
    commodity=models.CharField(max_length=100,blank=True)
    iso_reference=models.CharField(max_length=100,blank=True)
    hsn_description=models.CharField(max_length=250,blank=True)
    text_reference=models.CharField(max_length=150,blank=True)
    note=models.CharField(max_length=500,blank=True)
    reorder_level=models.DecimalField(max_digits=14,decimal_places=3,default=0)
    active=models.BooleanField(default=True)

class Product(models.Model):
    sku=models.CharField(primary_key=True,max_length=32)
    name=models.CharField(max_length=100)
    category=models.CharField(max_length=100)
    uom=models.CharField(max_length=3,choices=[('PCS','Pieces'),('KG','Kilograms')])
    unit_price=models.PositiveBigIntegerField(help_text='Indian paise')
    item=models.ForeignKey(Item,on_delete=models.PROTECT,related_name='skus')
    pilot_enabled=models.BooleanField(default=False,editable=False)
    pack=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    manufacturer=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    brand=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    sub_brand=models.ForeignKey(CatalogTerm,on_delete=models.PROTECT,related_name='+',null=True,blank=True)
    print_name=models.CharField(max_length=100,blank=True)
    description=models.CharField(max_length=500,blank=True)
    legacy_code=models.CharField(max_length=40,blank=True)
    barcode=models.CharField(max_length=64,blank=True)
    retail_uom=models.CharField(max_length=3,choices=UNIT_TYPES,default='PCS')
    item_ratio=models.DecimalField(max_digits=12,decimal_places=6,default=1)
    retail_ratio=models.DecimalField(max_digits=12,decimal_places=6,default=1)
    expiry_days=models.PositiveIntegerField(null=True,blank=True)
    old_days=models.PositiveIntegerField(null=True,blank=True)
    reverify_days=models.PositiveIntegerField(null=True,blank=True)
    weight_grams=models.PositiveIntegerField(null=True,blank=True)
    rack=models.CharField(max_length=100,blank=True)
    ingredients=models.CharField(max_length=1000,blank=True)
    sample_only=models.BooleanField(default=False)
    price_list_active=models.BooleanField(default=True)
    omit_bill_print=models.BooleanField(default=False)
    allow_zero_rate=models.BooleanField(default=False)
    mrp2=models.PositiveBigIntegerField(null=True,blank=True)
    mrp3=models.PositiveBigIntegerField(null=True,blank=True)
    employee_mrp=models.PositiveBigIntegerField(null=True,blank=True)
    base_rate=models.PositiveBigIntegerField(null=True,blank=True)
    factory_price=models.PositiveBigIntegerField(null=True,blank=True)
    min_sales_gross=models.PositiveBigIntegerField(null=True,blank=True)
    active=models.BooleanField(default=True)
    class Meta:
        constraints=[models.CheckConstraint(condition=Q(unit_price__gt=0),name='price_positive'),models.CheckConstraint(condition=Q(uom__in=['PCS','KG']),name='valid_uom'),
            models.CheckConstraint(condition=Q(item_ratio__gt=0,retail_ratio__gt=0),name='positive_sku_ratios'),
            models.CheckConstraint(condition=Q(old_days__isnull=True)|Q(expiry_days__isnull=False,old_days__lt=F('expiry_days')),name='sku_old_before_expiry'),
            models.UniqueConstraint(fields=['barcode'],condition=~Q(barcode=''),name='unique_nonblank_barcode')]

class SKUBatch(models.Model):
    product=models.ForeignKey(Product,on_delete=models.PROTECT,related_name='batches')
    code=models.CharField(max_length=48,unique=True)
    manufactured_on=models.DateField()
    created_at=models.DateTimeField(auto_now_add=True)
    expiry_days=models.PositiveIntegerField(null=True)
    old_days=models.PositiveIntegerField(null=True)
    expires_on=models.DateField(null=True)
    old_on=models.DateField(null=True)
    max_sales_on=models.DateField(null=True)
    # Price snapshots in paise, not operational prices or tax invoices.
    mrp1=models.PositiveBigIntegerField()
    mrp2=models.PositiveBigIntegerField(null=True)
    mrp3=models.PositiveBigIntegerField(null=True)
    employee_mrp=models.PositiveBigIntegerField(null=True)
    base_rate=models.PositiveBigIntegerField(null=True)
    min_sales_gross=models.PositiveBigIntegerField(null=True)
    allow_loose_sales=models.BooleanField(default=False)
    note=models.CharField(max_length=250,blank=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['product','manufactured_on'],name='one_reference_batch_per_day'),
            models.CheckConstraint(condition=Q(expires_on__isnull=True)|Q(expires_on__gte=F('manufactured_on')),name='batch_expiry_valid'),
            models.CheckConstraint(condition=Q(max_sales_on__isnull=True)|Q(max_sales_on__gte=F('manufactured_on')),name='batch_sales_date_valid')]

class Stock(models.Model):
    branch=models.ForeignKey(Branch,on_delete=models.PROTECT)
    product=models.ForeignKey(Product,on_delete=models.PROTECT)
    qty=models.BigIntegerField(default=0,help_text='Thousandths of UOM')
    class Meta:
        constraints=[models.UniqueConstraint(fields=['branch','product'],name='unique_branch_product'),models.CheckConstraint(condition=Q(qty__gte=0),name='stock_nonnegative')]

class Sale(models.Model):
    branch=models.ForeignKey(Branch,on_delete=models.PROTECT)
    actor=models.CharField(max_length=60)
    created_at=models.DateTimeField(auto_now_add=True)
    sale_day=models.DateField()
    method=models.CharField(max_length=4,choices=[('CASH','Cash'),('UPI','UPI'),('CARD','Card')])
    total=models.PositiveBigIntegerField()
    status=models.CharField(max_length=8,default='posted',choices=[('posted','Posted'),('reversed','Reversed')])
    request_key=models.CharField(max_length=100,unique=True)
    request_hash=models.CharField(max_length=64)
    reversed_at=models.DateTimeField(null=True,blank=True)
    reverse_reason=models.CharField(max_length=250,blank=True)
    return_disposition=models.CharField(max_length=8,blank=True)
    class Meta:
        indexes=[models.Index(fields=['branch','sale_day'],name='sales_branch_day')]
        constraints=[models.CheckConstraint(condition=Q(status__in=['posted','reversed']),name='sale_status_valid'),models.CheckConstraint(condition=Q(method__in=['CASH','UPI','CARD']),name='sale_method_valid')]

class SaleItem(models.Model):
    sale=models.ForeignKey(Sale,on_delete=models.PROTECT,related_name='items')
    product=models.ForeignKey(Product,on_delete=models.PROTECT)
    name=models.CharField(max_length=100)
    uom=models.CharField(max_length=3)
    qty=models.PositiveBigIntegerField()
    unit_price=models.PositiveBigIntegerField()
    amount=models.PositiveBigIntegerField()
    class Meta:
        constraints=[models.UniqueConstraint(fields=['sale','product'],name='unique_sale_product'),models.CheckConstraint(condition=Q(qty__gt=0,amount__gt=0,unit_price__gt=0),name='line_positive')]

class Movement(models.Model):
    at=models.DateTimeField(auto_now_add=True)
    actor=models.CharField(max_length=60)
    branch=models.ForeignKey(Branch,on_delete=models.PROTECT)
    product=models.ForeignKey(Product,on_delete=models.PROTECT)
    qty_change=models.BigIntegerField()
    kind=models.CharField(max_length=30)
    reference=models.CharField(max_length=100)
    note=models.CharField(max_length=250,blank=True)
    class Meta:
        indexes=[models.Index(fields=['branch','product','kind'],name='movement_lookup')]
        constraints=[models.CheckConstraint(condition=~Q(qty_change=0),name='movement_nonzero'),models.UniqueConstraint(fields=['branch','product','reference'],condition=Q(kind='receipt'),name='unique_goods_receipt'),models.UniqueConstraint(fields=['reference'],condition=Q(kind='transfer_out'),name='unique_transfer_out')]

class Audit(models.Model):
    at=models.DateTimeField(auto_now_add=True)
    actor=models.CharField(max_length=60)
    action=models.CharField(max_length=50)
    details=models.TextField()
