"""Reference catalog safety and BRD batch rules."""
from datetime import date,timedelta
from django.test import TestCase
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient
from .models import CatalogTerm,Item,Product,SKUBatch,Stock,Movement,Sale
from .services import add_user

PW='Synthetic-only_Catalog!493'
class CatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_pilot',verbosity=0)
        cls.admin=add_user('catalog.admin',PW,'ADMIN',initial=True)
        cls.cashier=add_user('catalog.cashier',PW,'CASHIER',branch='B01')
    def setUp(self):
        self.c=APIClient(enforce_csrf_checks=True)
        self.c.force_login(self.admin);self.c.get('/')
        self.category=CatalogTerm.objects.filter(kind='CATEGORY',name='Bread').get().pk
    def post(self,path,data,status=200):
        r=self.c.post(path,data,format='json',HTTP_X_CSRFTOKEN=self.c.cookies['nexora_django_csrf'].value)
        self.assertEqual(r.status_code,status,r.content)
        return r.json()
    def item(self,**kw):return dict(code='IT100',name='Practice baked item',base_uom='PCS',disperse_uom='PCS',category=self.category,**kw)
    def sku(self,**kw):
        d=dict(sku='SKU100',item='IT100',name='Practice baked pack',uom='PCS',retail_uom='PCS',item_ratio=1,retail_ratio=1,unit_price='75',expiry_days=10,old_days=5)
        d.update(kw);return d
    def create(self):
        self.post('/api/catalog/items',self.item())
        self.post('/api/catalog/skus',self.sku())
    def test_legacy_catalog_mapping(self):
        self.assertEqual(Product.objects.count(),12)
        self.assertEqual(Item.objects.count(),12)
        self.assertEqual(SKUBatch.objects.count(),0)
        self.assertTrue(all(p.pilot_enabled and p.item_id==p.sku and p.retail_uom==p.uom for p in Product.objects.all()))
        self.assertContains(self.c.get('/'),'catalog.js')
    def test_term_duplicate_and_wrong_kind(self):
        t=self.post('/api/catalog/terms',dict(kind='PACK',name='Box'))['id']
        self.post('/api/catalog/terms',dict(kind='PACK',name='box'),409)
        bad=self.item();bad['category']=t
        self.post('/api/catalog/items',bad,400)
        self.post('/api/catalog/items',self.item())
        self.post('/api/catalog/skus',self.sku(pack=t))
    def test_two_skus_one_item_no_inventory(self):
        balances=list(Stock.objects.order_by('pk').values_list('pk','qty'))
        m=Movement.objects.count();self.create()
        self.post('/api/catalog/skus',self.sku(sku='SKU101',name='Six pack',item_ratio=6,retail_ratio=6))
        self.assertEqual(Item.objects.get(pk='IT100').skus.count(),2)
        self.assertFalse(Product.objects.get(pk='SKU100').pilot_enabled)
        self.assertEqual(balances,list(Stock.objects.order_by('pk').values_list('pk','qty')))
        self.assertEqual(Movement.objects.count(),m)
        self.assertEqual(Sale.objects.count(),0)
        state=self.c.get('/api/state?branch=B01').json()
        self.assertNotIn('SKU100',[p['sku'] for p in state['products']])
    def test_invalid_ratios_and_expiry(self):
        self.post('/api/catalog/items',self.item())
        for bad in [self.sku(item_ratio='0'),self.sku(item_ratio='1.5'),self.sku(old_days=10),self.sku(expiry_days=None,old_days=5),self.sku(retail_uom='KG')]:
            self.post('/api/catalog/skus',bad,400)
        self.assertFalse(Product.objects.filter(pk='SKU100').exists())
        k=self.item();k.update(code='IT200',base_uom='KG',disperse_uom='G')
        self.post('/api/catalog/items',k)
        self.post('/api/catalog/skus',self.sku(item='IT200',uom='KG',retail_uom='G',retail_ratio=1000))
    def test_duplicate_barcode_and_identity(self):
        self.post('/api/catalog/items',self.item())
        self.post('/api/catalog/skus',self.sku(barcode='000123'))
        self.post('/api/catalog/skus',self.sku(sku='SKU101',barcode='000123'),409)
        self.post('/api/catalog/skus/SKU100',self.sku(sku='SKU101'),409)
        self.post('/api/catalog/skus/SKU100',self.sku(uom='KG',retail_uom='KG'),400)
        self.post('/api/catalog/skus',self.sku(),409)
    def test_item_archive_guard(self):
        self.create()
        self.post('/api/catalog/items/IT100',self.item(active=False),409)
        self.post('/api/catalog/skus/SKU100',self.sku(active=False))
        self.post('/api/catalog/items/IT100',self.item(active=False))
        self.post('/api/catalog/skus/SKU100',self.sku(),409)
    def test_batch_snapshot_and_code(self):
        self.create()
        d=date(2025,12,24)
        resp=self.post('/api/catalog/batches',dict(sku='SKU100',manufactured_on=str(d)))
        self.assertEqual(resp['code'],'SKU100L2524')
        b=SKUBatch.objects.get(pk=resp['id'])
        self.assertEqual(b.expires_on,d+timedelta(days=10))
        self.assertEqual(b.old_on,d+timedelta(days=5))
        self.assertEqual(b.max_sales_on,b.expires_on);self.assertEqual(b.mrp1,7500)
        self.post('/api/catalog/batches',dict(sku='SKU100',manufactured_on=str(d)),409)
        self.post('/api/catalog/skus/SKU100',self.sku(expiry_days=20,unit_price='90'))
        b.refresh_from_db();self.assertEqual(b.mrp1,7500);self.assertEqual(b.expiry_days,10)
        self.post('/api/catalog/skus/SKU100',self.sku(item_ratio=2),409)
        self.assertFalse(Stock.objects.filter(product_id='SKU100').exists())
    def test_batch_dates(self):
        self.create();mfg=timezone.localdate()-timedelta(days=1)
        for d in [dict(sku='SKU100',manufactured_on=str(timezone.localdate()+timedelta(days=1))),dict(sku='SKU100',manufactured_on=str(mfg),max_sales_on=str(mfg+timedelta(days=11))),dict(sku='SKU100',manufactured_on=str(mfg),max_sales_on=str(mfg-timedelta(days=1)))]:
            self.post('/api/catalog/batches',d,400)
        self.assertEqual(SKUBatch.objects.count(),0)
    def test_reference_sku_blocked_from_pilot(self):
        self.create()
        self.post('/api/products',dict(sku='SKU100',name='Practice baked pack',category='Bread',uom='PCS',unit_price='75'),409)
        self.post('/api/stock/receive',dict(branch='B01',sku='SKU100',quantity='1',reference='G1'),404)
        self.post('/api/checkout',dict(branch='B01',method='CASH',key='reference-only-001',lines=[dict(sku='SKU100',quantity='1',expected_unit_price=7500)]),400)
        self.assertFalse(Stock.objects.filter(product_id='SKU100').exists())
    def test_permissions(self):
        self.assertEqual(self.c.post('/api/catalog/items',self.item(),format='json').status_code,403)
        self.c.force_login(self.cashier);self.c.get('/')
        self.assertEqual(self.c.get('/api/catalog').status_code,403)
        self.post('/api/catalog/items',self.item(),403)
        self.c.logout();self.assertEqual(self.c.get('/api/catalog').status_code,403)
    def test_pilot_sku_protection(self):
        p=Product.objects.get(pk='P003')
        d=self.sku(sku=p.sku,item=p.item_id,name=p.name,unit_price='45',sample_only=True,expiry_days=None,old_days=None)
        self.post('/api/catalog/skus/P003',d,409)
        d['sample_only']=False
        self.post('/api/catalog/skus/P003',d)
        self.assertTrue(Product.objects.get(pk='P003').pilot_enabled)
        self.assertEqual(Stock.objects.get(branch_id='B01',product_id=p.sku).qty,55000)
