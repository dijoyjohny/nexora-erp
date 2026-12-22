from django.test import TestCase,Client,TransactionTestCase,override_settings
from django.core.management import call_command
from django.core.cache import cache
from django.db import connection,close_old_connections
from django.db.models import Sum
from rest_framework.test import APIClient
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from .models import Stock,Sale,Movement,Product
from . import services as svc
from optimization.allocation import plan_two_branches

PW='Training-Only_Orange!49'
@override_settings(DEBUG=True)
class APIFlow(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_pilot',verbosity=0)
    def setUp(self):
        cache.clear()
        self.c=APIClient(enforce_csrf_checks=True)
        self.c.get('/')
        self.post('/api/setup',{'username':'erp.admin','password':PW},200)
    def post(self,url,data,status=None,c=None):
        c=c or self.c
        token=c.cookies['nexora_django_csrf'].value
        r=c.post(url,data,format='json',HTTP_X_CSRFTOKEN=token)
        if status is not None:self.assertEqual(r.status_code,status,getattr(r,'data',r.content[:300]))
        return r
    def bill(self,**kwargs):
        return {'branch':'B01','method':'CASH','key':'sample-request-1234','lines':[{'sku':'P001','quantity':'2','expected_unit_price':65000},{'sku':'P003','quantity':'1','expected_unit_price':4500}],**kwargs}
    def stock(self,b,sku):return Stock.objects.get(branch_id=b,product_id=sku).qty
    def test_checkout_price_stock_and_export(self):
        r=self.post('/api/checkout',self.bill(),200).json()
        self.assertEqual(r['total'],134500);self.assertEqual(self.stock('B01','P001'),16000);self.assertEqual(self.stock('B01','P003'),54000);self.assertEqual(self.stock('B02','P001'),15000)
        self.assertEqual(self.c.get('/api/receipts/'+str(r['id'])).json()['total'],134500)
        self.assertIn(b'Chocolate cake',self.c.get('/api/export.csv?branch=B01').content)
    def test_repeat_checkout_and_conflict(self):
        r=self.post('/api/checkout',self.bill(),200).json();r2=self.post('/api/checkout',self.bill(),200).json()
        self.assertEqual(r['id'],r2['id']);self.assertEqual(Sale.objects.count(),1);self.assertEqual(self.stock('B01','P001'),16000)
        self.post('/api/checkout',self.bill(method='CARD'),409)
    def test_atomic_insufficient_stock(self):
        bill=self.bill();bill['lines'][1]['quantity']='1000';self.post('/api/checkout',bill,409)
        self.assertEqual(self.stock('B01','P001'),18000);self.assertEqual(Sale.objects.count(),0)
    def test_price_change_rejected(self):
        bill=self.bill();bill['lines'][0]['expected_unit_price']=64000;self.post('/api/checkout',bill,409);self.assertEqual(Sale.objects.count(),0)
    def test_weight_precision(self):
        r=self.post('/api/checkout',self.bill(lines=[{'sku':'P009','quantity':'0.375','expected_unit_price':52000}]),200).json();self.assertEqual(r['total'],19500);self.assertEqual(self.stock('B01','P009'),9625)
    def test_piece_fraction_rejected(self):
        bill=self.bill();bill['lines'][0]['quantity']='0.5';self.post('/api/checkout',bill,400)
    def test_transfer_and_receive(self):
        r={'branch':'B01','sku':'P001','quantity':'2','reference':'GRN1'};self.post('/api/stock/receive',r,200);self.post('/api/stock/receive',r,409)
        t={'source':'B01','destination':'B02','sku':'P001','quantity':'4','reference':'T1'};self.post('/api/stock/transfer',t,200);self.post('/api/stock/transfer',t,409)
        self.assertEqual(self.stock('B01','P001'),16000);self.assertEqual(self.stock('B02','P001'),19000)
    def test_invalid_transfer_rolls_back(self):
        self.post('/api/stock/transfer',{'source':'B01','destination':'B99','sku':'P001','quantity':'4','reference':'T2'},409);self.assertEqual(self.stock('B01','P001'),18000)
    def test_reverse_restock_and_once(self):
        r=self.post('/api/checkout',self.bill(),200).json();u='/api/receipts/'+str(r['id'])+'/reverse'
        d={'reason':'Practice reversal','disposition':'restock'};self.post(u,d,200);self.post(u,d,409);self.assertEqual(self.stock('B01','P001'),18000)
    def test_reverse_discard(self):
        r=self.post('/api/checkout',self.bill(),200).json();self.post('/api/receipts/'+str(r['id'])+'/reverse',{'reason':'Not sellable','disposition':'discard'},200);self.assertEqual(self.stock('B01','P001'),16000)
    def test_cashier_restrictions(self):
        self.post('/api/users',{'username':'cashier.a','password':PW,'role':'CASHIER','branch':'B01'},200)
        r=self.post('/api/checkout',self.bill(branch='B02'),200).json()
        c=APIClient(enforce_csrf_checks=True);c.get('/');self.post('/api/login',{'username':'cashier.a','password':PW},200,c)
        self.assertEqual(c.get('/api/state?branch=B02').status_code,403);self.assertEqual(c.get('/api/state?branch=B01').status_code,200)
        self.assertEqual(c.get('/api/receipts/'+str(r['id'])).status_code,403);self.assertEqual(c.get('/api/export.csv?branch=B02').status_code,403)
        self.post('/api/checkout',self.bill(branch='B02',key='another-request-123'),403,c);self.post('/api/stock/receive',{'branch':'B01','sku':'P001','quantity':'1','reference':'x'},403,c);self.assertEqual(c.get('/api/brief').status_code,403)
    def test_csrf_and_unauthorized(self):
        self.assertEqual(self.c.post('/api/checkout',self.bill(),format='json').status_code,403)
        c=APIClient(enforce_csrf_checks=True);self.assertEqual(c.get('/api/state').status_code,403);self.assertEqual(c.post('/api/login',{'username':'erp.admin','password':PW},format='json').status_code,403)
    def test_setup_once(self):self.post('/api/setup',{'username':'other.admin','password':PW},409)
    def test_product_master(self):
        d={'sku':'NEW1','name':'New practice item','category':'Bread','uom':'PCS','unit_price':'65.50','active':True};self.post('/api/products',d,200);self.assertEqual(Product.objects.get(pk='NEW1').unit_price,6550);self.assertEqual(self.stock('B01','NEW1'),0);self.assertEqual(self.stock('B02','NEW1'),0);self.post('/api/products',{**d,'uom':'KG'},409)
    def test_seed_idempotent(self):
        self.post('/api/checkout',self.bill(),200);call_command('seed_pilot',verbosity=0);self.assertEqual(self.stock('B01','P001'),16000)
    def test_ledger_reconciliation(self):
        self.post('/api/checkout',self.bill(),200)
        for row in Stock.objects.all():self.assertEqual(row.qty,Movement.objects.filter(branch=row.branch,product=row.product).aggregate(total=Sum('qty_change',default=0))['total'])
    def test_planner_read_only(self):
        d={'sku':'P001','forecast_a':'10','safety_a':'2','forecast_b':'20','safety_b':'2','capacity':'100'};r=self.post('/api/plan',d,200).json()
        self.assertEqual(r['status'],'OPTIMAL');self.assertEqual(r['a_to_b'],6000);self.assertEqual(r['shortage_after'],1000);self.assertEqual(self.stock('B01','P001'),18000);self.assertEqual(self.stock('B02','P001'),15000)
        self.assertEqual(self.c.get('/api/brief?branch=B01').json()['mode'],'rules')
    def test_planner_capacity(self):
        self.assertEqual(plan_two_branches(18,15,12,22,3)['a_to_b'],3)
        self.assertEqual(plan_two_branches(3,4,8,10,8)['a_to_b'],0)

class ConcurrentCheckout(TransactionTestCase):
    def test_postgres_serializes_last_item(self):
        if connection.vendor!='postgresql':self.skipTest('PostgreSQL concurrency test')
        call_command('seed_pilot',verbosity=0);u={'username':'test','role':'ADMIN','branch':None};barrier=Barrier(2)
        def run(i):
            close_old_connections();barrier.wait(timeout=10)
            try:
                svc.checkout(u,'B01','CASH',[{'sku':'P001','quantity':'18','expected_unit_price':65000}],f'parallel-request-{i}');return 'posted'
            except svc.Conflict:return 'conflict'
            finally:close_old_connections()
        with ThreadPoolExecutor(2) as pool:result=list(pool.map(run,[1,2]))
        self.assertCountEqual(result,['posted','conflict']);self.assertEqual(Stock.objects.get(branch_id='B01',product_id='P001').qty,0);self.assertEqual(Sale.objects.count(),1)
