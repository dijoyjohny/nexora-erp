import csv
from decimal import Decimal
from django.contrib.auth import authenticate,login,logout,get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie,csrf_protect
from django.db import IntegrityError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny,BasePermission
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.exceptions import PermissionDenied,ValidationError,APIException,NotFound
from . import services as svc,serializers as ser
from .models import Profile,Product,Stock,SaleItem,PilotControl
from .domain import scaled
from intelligence.briefing import brief
from optimization.allocation import plan_two_branches

User=get_user_model()
@ensure_csrf_cookie
def home(request):return render(request,'operations/index.html')

class ERPUser(BasePermission):
    def has_permission(self,request,view):return svc.principal(request.user) is not None
class AdminUser(ERPUser):
    def has_permission(self,request,view):
        u=svc.principal(request.user);return u is not None and u['role']=='ADMIN'

class ConflictAPI(APIException):status_code=409;default_detail='Conflict.'
@method_decorator(csrf_protect,name='dispatch')
class Base(APIView):
    permission_classes=[ERPUser]
    def who(self,request):return svc.principal(request.user)
    def data(self,typ,request):
        s=typ(data=request.data);s.is_valid(raise_exception=True);return s.validated_data
    def handle_exception(self,exc):
        if isinstance(exc,svc.Forbidden):exc=PermissionDenied(str(exc))
        elif isinstance(exc,svc.Conflict):exc=ConflictAPI(str(exc))
        elif isinstance(exc,svc.Missing):exc=NotFound(str(exc))
        elif isinstance(exc,DjangoValidationError):exc=ValidationError({'detail':'; '.join(exc.messages)})
        elif isinstance(exc,ValueError):exc=ValidationError({'detail':str(exc)})
        elif isinstance(exc,IntegrityError):exc=ConflictAPI('A database constraint rejected this operation.')
        return super().handle_exception(exc)

class Session(Base):
    permission_classes=[AllowAny]
    @method_decorator(ensure_csrf_cookie)
    def get(self,request):return Response({'setup':not User.objects.exists(),'user':self.who(request)})
class Setup(Base):
    permission_classes=[AllowAny];throttle_classes=[ScopedRateThrottle];throttle_scope='setup'
    def post(self,request):
        from django.conf import settings
        if not settings.DEBUG or request.META.get('REMOTE_ADDR') not in ('127.0.0.1','::1'):raise PermissionDenied('Initial setup is local-only.')
        d=self.data(ser.Login,request);u=svc.add_user(**d,role='ADMIN',initial=True)
        login(request,u);return Response({'ok':True})
class Login(Base):
    permission_classes=[AllowAny];throttle_classes=[ScopedRateThrottle];throttle_scope='login'
    def post(self,request):
        d=self.data(ser.Login,request);u=authenticate(request,username=d['username'].strip().lower(),password=d['password'])
        if not u or not svc.principal(u):raise PermissionDenied('Invalid username or password.')
        login(request,u);return Response({'ok':True})
class Logout(Base):
    def post(self,request):logout(request);return Response({'ok':True})
class State(Base):
    def get(self,request):return Response(svc.state(self.who(request),request.query_params.get('branch','B01')))
class Products(Base):
    permission_classes=[AdminUser]
    def post(self,request):svc.update_product(self.who(request),**self.data(ser.Product,request));return Response({'ok':True})
class Checkout(Base):
    def post(self,request):return Response(svc.checkout(self.who(request),**self.data(ser.Bill,request)))
class Receipt(Base):
    def get(self,request,sale_id):return Response(svc.receipt(self.who(request),sale_id))
class Reverse(Base):
    permission_classes=[AdminUser]
    def post(self,request,sale_id):return Response(svc.reverse(self.who(request),sale_id,**self.data(ser.Reversal,request)))
class Receive(Base):
    permission_classes=[AdminUser]
    def post(self,request):
        d=self.data(ser.GoodsReceipt,request);svc.receive(self.who(request),d['branch'],d['sku'],d['quantity'],d['reference']);return Response({'ok':True})
class Transfer(Base):
    permission_classes=[AdminUser]
    def post(self,request):
        d=self.data(ser.Transfer,request);svc.transfer(self.who(request),d['source'],d['destination'],d['sku'],d['quantity'],d['reference']);return Response({'ok':True})
class Users(Base):
    permission_classes=[AdminUser]
    def get(self,request):return Response([{'username':p.user.username,'role':p.role,'branch':p.branch_id,'active':p.user.is_active} for p in Profile.objects.select_related('user').order_by('user__username')])
    def post(self,request):svc.add_user(**self.data(ser.Account,request),actor=self.who(request)['username']);return self.get(request)
class Export(Base):
    def get(self,request):
        branch=request.query_params.get('branch','B01');svc.authorize(self.who(request),branch)
        r=HttpResponse(content_type='text/csv; charset=utf-8');r['Content-Disposition']='attachment; filename=nexora_practice_transactions.csv';r.write('\ufeff')
        writer=csv.writer(r);writer.writerow(['Training receipt','Branch','Date','Tender','Status','SKU','Name','UOM','Quantity','Price INR','Amount INR'])
        def safe(value):return "'"+value if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')) else value
        for i in SaleItem.objects.filter(sale__branch_id=branch).select_related('sale').order_by('sale_id','product_id'):
            writer.writerow([safe(v) for v in [i.sale_id,branch,i.sale.sale_day,i.sale.method,i.sale.status,i.product_id,i.name,i.uom,Decimal(i.qty)/1000,Decimal(i.unit_price)/100,Decimal(i.amount)/100]])
        return r
class Brief(Base):
    permission_classes=[AdminUser]
    def get(self,request):return Response(brief(svc.state(self.who(request),request.query_params.get('branch','B01'))))
class Plan(Base):
    permission_classes=[AdminUser]
    def post(self,request):
        d=self.data(ser.Plan,request);p=Product.objects.filter(sku=d['sku'],active=True,pilot_enabled=True).first()
        if not p:raise svc.Missing('Product unavailable.')
        stock=dict(Stock.objects.filter(product=p,branch_id__in=['B01','B02']).values_list('branch_id','qty'))
        if len(stock)!=2:raise ValueError('Planner requires both pilot branches.')
        # PCS uses piece decisions (scale 1000); KG uses gram decisions (scale 1).
        unit=1000 if p.uom=='PCS' else 1
        def number(name):
            q=scaled(d[name],1000,name)
            if q%unit:raise ValueError('Piece products require whole quantities.')
            return q//unit
        a,b=stock['B01']//unit,stock['B02']//unit
        ta=number('forecast_a')+number('safety_a');tb=number('forecast_b')+number('safety_b')
        result=plan_two_branches(a,b,ta,tb,number('capacity'))
        return Response({**{k:v*unit if isinstance(v,int) else v for k,v in result.items()},'sku':p.sku,'uom':p.uom,'before_a':a*unit,'before_b':b*unit,'target_a':ta*unit,'target_b':tb*unit,'advisory':True})

# Organization reference records share the existing session and CSRF enforcement.
from . import organization as org
class Organization(Base):
    permission_classes=[AdminUser]
    def get(self,request):return Response(org.list_master(self.who(request)))
class OrganizationRecord(Base):
    permission_classes=[AdminUser]
    def post(self,request,kind,identity=None):
        serializer={'companies':org.CompanyInput,'branches':org.BranchInput,'stores':org.StoreInput}.get(kind)
        if serializer is None:raise svc.Missing('Unknown master type.')
        if kind=='stores' and identity is not None:
            if not identity.isascii() or not identity.isdigit() or len(identity)>18:raise ValueError('Invalid store record ID.')
            identity=int(identity)
        return Response(org.save_master(self.who(request),kind,self.data(serializer,request),identity))

from . import catalog as cat
class Catalog(Base):
    permission_classes=[AdminUser]
    def get(self,request):return Response(cat.master(self.who(request)))
class CatalogRecord(Base):
    permission_classes=[AdminUser]
    def post(self,request,kind,identity=None):
        if kind=='terms' and identity is None:return Response(cat.save_term(self.who(request),self.data(cat.TermInput,request)))
        if kind=='items':return Response(cat.save_item(self.who(request),self.data(cat.ItemInput,request),identity))
        if kind=='skus':return Response(cat.save_sku(self.who(request),self.data(cat.SKUInput,request),identity))
        if kind=='batches' and identity is None:return Response(cat.create_batch(self.who(request),self.data(cat.BatchInput,request)))
        raise svc.Missing('Unknown catalog operation.')

from .reporting import statement
class ManagementReport(Base):
    def get(self,request):
        return Response(statement(self.who(request),request.query_params.get('branch','all'),request.query_params.get('start'),request.query_params.get('end')))
class StatementExport(Base):
    def get(self,request):
        result=statement(self.who(request),request.query_params.get('branch','all'),request.query_params.get('start'),request.query_params.get('end'))
        kind=request.query_params.get('kind','sales')
        columns={'sales':['branch','method','receipts','sales'],'items':['sku','name','uom','qty','sales'],'stock':['branch','sku','name','uom','opening','opening_added','received','transfer_in','sold','transfer_out','restocked','other','closing','current']}
        sections={'sales':'tenders','items':'products','stock':'inventory'}
        if kind not in columns:raise ValueError('Unknown statement type.')
        r=HttpResponse(content_type='text/csv; charset=utf-8');r['Content-Disposition']=f'attachment; filename=nexora_practice_{kind}_statement.csv';r.write('\ufeff')
        writer=csv.writer(r)
        writer.writerow(['NEXORA TRAINING ONLY',str(result['start']),str(result['end']),result['scope']])
        writer.writerow(columns[kind]);money={'sales'};qty={'qty','opening','opening_added','received','transfer_in','sold','transfer_out','restocked','other','closing','current'}
        for row in result[sections[kind]]:
            values=[]
            for k in columns[kind]:
                v=row[k]
                if k in money:v=Decimal(v)/100
                elif k in qty:v=Decimal(v)/1000
                elif isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):v="'"+v
                values.append(v)
            writer.writerow(values)
        return r
