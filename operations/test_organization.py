"""Organization API regression coverage on the same PostgreSQL schema."""
from django.test import TestCase
from django.core.management import call_command
from rest_framework.test import APIClient
from .models import Company,Branch,PhysicalStore,Stock,Movement,Sale,Profile,Audit
from .services import add_user

ADMIN_PW='Synthetic-only_Orange!493'
class OrganizationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_pilot',verbosity=0)
        cls.admin=add_user('org.admin',ADMIN_PW,'ADMIN',initial=True)
        cls.cashier=add_user('org.cashier',ADMIN_PW,'CASHIER',branch='B01')
    def setUp(self):
        self.client=APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.admin);self.client.get('/')
    def post(self,kind,body,status=200,identity=None):
        url='/api/organization/'+kind+('/'+str(identity) if identity is not None else '')
        r=self.client.post(url,body,format='json',HTTP_X_CSRFTOKEN=self.client.cookies['nexora_django_csrf'].value)
        self.assertEqual(r.status_code,status,r.data)
        return r.json()
    def branch(self,**kwargs):
        return {'code':'F01','company':'PILOT','name':'Practice kitchen','branch_type':'FACTORY','dispatch_priority':10,**kwargs}
    def store(self,**kwargs):
        return {'code':'RM01','branch':'F01','name':'Raw materials store','store_type':'RAW_MATERIAL',**kwargs}
    def test_seed_structure(self):
        data=self.client.get('/api/organization').json()
        self.assertEqual([c['code'] for c in data['companies']],['PILOT'])
        self.assertEqual({b['code'] for b in data['branches']},{'B01','B02'})
        self.assertTrue(all(b['pilot_enabled'] for b in data['branches']))
        self.assertEqual(len(data['stores']),2)
        self.assertContains(self.client.get('/'),'organization.js')
    def test_create_edit_search_data_no_sales_or_stock(self):
        before=list(Stock.objects.order_by('pk').values_list('pk','qty'))
        movements=Movement.objects.count()
        self.post('companies',{'code':'new_co','name':'Training company','legal_name':'Practice Limited'})
        self.post('branches',self.branch(company='NEW_CO',zone='South'))
        r=self.post('stores',self.store())['id']
        self.post('stores',self.store(location='Building 2'),identity=r)
        self.assertEqual(PhysicalStore.objects.get(pk=r).location,'Building 2')
        self.assertEqual(Branch.objects.get(pk='F01').zone,'South')
        self.assertFalse(Branch.objects.get(pk='F01').pilot_enabled)
        self.assertEqual(before,list(Stock.objects.order_by('pk').values_list('pk','qty')))
        self.assertEqual(Movement.objects.count(),movements)
        self.assertEqual(Sale.objects.count(),0)
        self.assertEqual(Audit.objects.filter(action='organization_saved').count(),4)
        self.assertEqual({b['code'] for b in self.client.get('/api/state?branch=B01').json()['branches']},{'B01','B02'})
    def test_duplicate_and_invalid_code(self):
        self.post('branches',self.branch())
        self.post('branches',self.branch(code='f01',name='Duplicate'),409)
        self.post('branches',self.branch(code='F02',name='practice kitchen'),409)
        self.post('branches',self.branch(code='bad code'),400)
        self.post('branches',self.branch(code='F03',company='MISSING'),404)
        self.post('stores',self.store())
        self.post('stores',self.store(code='rm01',name='Duplicate'),409)
        self.post('stores',self.store(code='RM02',name='raw materials store'),409)
        self.post('stores',self.store(branch='B01'))
    def test_code_and_parent_immutable(self):
        self.post('companies',{'code':'C02','name':'Another company'})
        self.post('branches',self.branch())
        self.post('branches',self.branch(code='F02'),409,identity='F01')
        self.post('branches',self.branch(company='C02'),409,identity='F01')
        r=self.post('stores',self.store())['id']
        self.post('stores',self.store(branch='B01'),409,identity=r)
        self.post('stores',self.store(code='NEW'),409,identity=r)
    def test_archive_and_parent_integrity(self):
        self.post('companies',{'code':'C02','name':'Another company'})
        self.post('branches',self.branch(company='C02'))
        r=self.post('stores',self.store())['id']
        self.post('companies',{'code':'C02','name':'Another company','active':False},409,identity='C02')
        self.post('branches',self.branch(company='C02',active=False),409,identity='F01')
        self.post('stores',self.store(active=False),identity=r)
        self.post('branches',self.branch(company='C02',active=False),identity='F01')
        self.post('companies',{'code':'C02','name':'Another company','active':False},identity='C02')
        self.post('branches',self.branch(company='C02'),409,identity='F01')
        self.post('stores',self.store(),409,identity=r)
        self.post('branches',self.branch(code='B01',name='Pilot shop A',branch_type='RETAIL',active=False),409,identity='B01')
        self.post('branches',self.branch(code='B01',name='Pilot shop A',branch_type='FACTORY'),409,identity='B01')
    def test_reference_branch_cannot_operate(self):
        self.post('branches',self.branch())
        token=self.client.cookies['nexora_django_csrf'].value
        def api(url,data,status):
            r=self.client.post(url,data,format='json',HTTP_X_CSRFTOKEN=token);self.assertEqual(r.status_code,status,r.data)
        before=Stock.objects.get(branch_id='B01',product_id='P001').qty
        self.assertEqual(self.client.get('/api/state?branch=F01').status_code,403)
        self.assertEqual(self.client.get('/api/export.csv?branch=F01').status_code,403)
        api('/api/checkout',{'branch':'F01','method':'CASH','key':'reference-only-100','lines':[{'sku':'P001','quantity':'1','expected_unit_price':65000}]},403)
        api('/api/stock/receive',{'branch':'F01','sku':'P001','quantity':'1','reference':'R1'},409)
        api('/api/stock/transfer',{'source':'B01','destination':'F01','sku':'P001','quantity':'1','reference':'T1'},409)
        api('/api/users',{'username':'new.cashier','password':ADMIN_PW,'role':'CASHIER','branch':'F01'},400)
        api('/api/products',{'sku':'PNEW','name':'Example loaf','category':'Bread','uom':'PCS','unit_price':'20'},200)
        self.assertFalse(Stock.objects.filter(branch_id='F01').exists())
        self.assertEqual(before,Stock.objects.get(branch_id='B01',product_id='P001').qty)
        self.assertEqual(Sale.objects.count(),0)
    def test_cashier_and_csrf_and_anonymous(self):
        self.assertEqual(self.client.post('/api/organization/branches',self.branch(),format='json').status_code,403)
        self.client.force_login(self.cashier);self.client.get('/')
        self.assertEqual(self.client.get('/api/organization').status_code,403)
        self.post('branches',self.branch(),403)
        self.client.logout()
        self.assertEqual(self.client.get('/api/organization').status_code,403)
    def test_client_cannot_set_pilot_flag(self):
        self.post('branches',self.branch(pilot_enabled=True))
        self.assertFalse(Branch.objects.get(pk='F01').pilot_enabled)
