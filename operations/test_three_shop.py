from django.test import TestCase
from django.core.management import call_command,CommandError
from django.utils import timezone
from django.db.models import Sum
from rest_framework.test import APIClient
from .models import Branch,Stock,Product,PhysicalStore,Movement,Sale,PilotControl
from . import services as svc

PW='Synthetic-Training_Only!583'
class ThreeShopTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_pilot',verbosity=0)
        cls.admin=svc.add_user('pilot.admin',PW,'ADMIN',initial=True)
        # Prior practice receipt and balance must not be reset.
        svc.checkout(svc.principal(cls.admin),'B01','CASH',[{'sku':'P001','quantity':'2','expected_unit_price':65000}],'pre-three-shop-receipt')
        call_command('configure_three_shop_pilot',verbosity=0)
        for b in ('B01','B02','B03'):svc.add_user('cashier.'+b.lower(),PW,'CASHIER',branch=b)
    def setUp(self):
        self.c=APIClient(enforce_csrf_checks=True);self.c.force_login(self.admin);self.c.get('/')
    def post(self,path,data,expected=200,client=None):
        c=client or self.c;r=c.post(path,data,format='json',HTTP_X_CSRFTOKEN=c.cookies['nexora_django_csrf'].value)
        self.assertEqual(r.status_code,expected,r.content)
        return r.json()
    def test_upgrade_keeps_old_stock_and_adds_three_shops(self):
        self.assertEqual(dict(Branch.objects.filter(pilot_enabled=True).values_list('code','name')),{'B01':'Jubilee','B02':'Neyyattinkara','B03':'Kothamangalam'})
        self.assertEqual(Product.objects.filter(pilot_enabled=True).count(),15)
        self.assertEqual(Stock.objects.filter(branch_id='B03').count(),15)
        self.assertEqual(Stock.objects.get(branch_id='B01',product_id='P001').qty,16000)
        self.assertEqual(Sale.objects.count(),1)
        self.assertTrue(PhysicalStore.objects.filter(branch_id='B03').exists())
        self.assertContains(self.c.get('/'),'reports.js')
        snapshot=list(Stock.objects.order_by('pk').values_list('pk','qty'));count=Movement.objects.count()
        call_command('configure_three_shop_pilot',verbosity=0)
        self.assertEqual(snapshot,list(Stock.objects.order_by('pk').values_list('pk','qty')))
        self.assertEqual(count,Movement.objects.count())
    def cashier(self,b):
        from django.contrib.auth import get_user_model
        u=get_user_model().objects.get(username='cashier.'+b.lower());c=APIClient(enforce_csrf_checks=True);c.force_login(u);c.get('/');return c
    def test_three_sessions_bill_and_scope(self):
        for i,(b,method,sku,price) in enumerate([('B01','CASH','P012',1000),('B02','UPI','P003',4500),('B03','CARD','P014',6000)]):
            c=self.cashier(b)
            self.post('/api/checkout',{'branch':b,'method':method,'key':f'pilot-new-receipt-{i:02d}','lines':[{'sku':sku,'quantity':'1','expected_unit_price':price}]},client=c)
            r=c.get('/api/management-report').json()
            self.assertEqual([s['code'] for s in r['branches']],[b])
            self.assertEqual({x['branch_id'] for x in r['inventory']},{b})
            self.assertEqual(c.get('/api/management-report?branch='+('B02' if b=='B01' else 'B01')).status_code,403)
        r=self.c.get('/api/management-report').json()
        self.assertEqual(r['totals']['sales'],130000+1000+4500+6000)
        self.assertEqual(r['totals']['receipts'],4)
        self.assertEqual(sum(x['sales'] for x in r['tenders']),r['totals']['sales'])
        self.assertEqual(sum(x['sales'] for x in r['products']),r['totals']['sales'])
        self.assertEqual(sum(x['sales'] for x in r['daily']),r['totals']['sales'])
        self.assertTrue(r['insights'])
    def test_reverse_excluded_without_fictitious_refund(self):
        s=Sale.objects.first();self.post(f'/api/receipts/{s.pk}/reverse',{'reason':'Practice return','disposition':'restock'})
        r=self.c.get('/api/management-report').json()
        self.assertEqual(r['totals']['sales'],0);self.assertEqual(r['totals']['reversed'],1);self.assertEqual(r['totals']['reversed_value'],130000)
        self.assertEqual(r['tenders'],[])
        for x in r['inventory']:self.assertEqual(x['closing'],x['current'])
    def test_stock_statement_and_csv_scope(self):
        r=self.c.get('/api/management-report').json()
        for x in r['inventory']:
            self.assertEqual(x['opening']+x['opening_added']+x['received']+x['transfer_in']-x['sold']-x['transfer_out']+x['restocked']+x['other'],x['closing'])
            self.assertEqual(x['closing'],x['current'])
        c=self.cashier('B03')
        for kind in ('sales','items','stock'):
            self.assertEqual(c.get(f'/api/statement.csv?branch=B01&kind={kind}').status_code,403)
            self.assertEqual(c.get(f'/api/statement.csv?kind={kind}').status_code,200)
        csv=c.get('/api/statement.csv?kind=stock').content.decode('utf-8-sig')
        self.assertIn('Kothamangalam',csv);self.assertNotIn('Jubilee',csv)
    def test_date_filter_and_unknown_branch(self):
        self.assertEqual(self.c.get('/api/management-report?start=invalid').status_code,400)
        self.assertEqual(self.c.get('/api/management-report?start=2020-01-01').status_code,400)
        self.assertEqual(self.c.get('/api/management-report?branch=B99').status_code,404)
        self.assertEqual(APIClient().get('/api/management-report').status_code,403)
