"""Business operations. Every stock-changing service is atomic.
The singleton lock serializes writes for the two-branch pilot. Replace it with
per-SKU/branch locks and load-test before a multi-store rollout.
"""
import hashlib,json
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction,IntegrityError
from django.db.models import F,Sum,Count
from django.utils import timezone
from .domain import quantity,price,line_amount,clean_text
from .models import PilotControl,Branch,Profile,Product,Stock,Sale,SaleItem,Movement,Audit
User=get_user_model()
class Conflict(Exception):pass
class Forbidden(Exception):pass
class Missing(Exception):pass

def lock_pilot():
    return PilotControl.objects.select_for_update().get(pk=1)

def log(actor,action,details):Audit.objects.create(actor=actor,action=action,details=details)
def principal(user):
    if not user.is_authenticated or not user.is_active:return None
    p=Profile.objects.filter(user=user).first()
    return {'username':user.username,'role':p.role,'branch':p.branch_id} if p else None

def authorize(user,branch):
    if user['role']!='ADMIN' and user['branch']!=branch:raise Forbidden('That branch is outside your assigned access.')
    b=Branch.objects.filter(pk=branch).first()
    if not b:raise Missing('Unknown branch.')
    if not (b.pilot_enabled and b.active and b.company.active):raise Forbidden('This branch is reference-only or inactive; operations are not enabled.')
def admin(user):
    if user['role']!='ADMIN':raise Forbidden('Administrator access required.')

def branches_for(user):
    qs=Branch.objects.filter(pilot_enabled=True,active=True,company__active=True).order_by('code')
    return qs if user['role']=='ADMIN' else qs.filter(code=user['branch'])

def move(actor,branch,sku,delta,kind,ref,note):
    if not Branch.objects.filter(pk=branch,pilot_enabled=True,active=True,company__active=True).exists():
        raise Conflict('Invalid or reference-only stock location.')
    if not Product.objects.filter(pk=sku,pilot_enabled=True).exists():raise Conflict('SKU is reference-only or unknown.')
    count=Stock.objects.filter(branch_id=branch,product_id=sku,qty__gte=max(0,-delta)).update(qty=F('qty')+delta)
    if count!=1:raise Conflict('Insufficient stock or invalid stock location.')
    Movement.objects.create(actor=actor,branch_id=branch,product_id=sku,qty_change=delta,kind=kind,reference=ref,note=note)

@transaction.atomic
def add_user(username,password,role,branch=None,actor=None,initial=False):
    control=lock_pilot()
    if not control.seeded:raise Conflict('Run the seed_pilot management command first.')
    if initial and User.objects.exists():raise Conflict('Setup already complete.')
    username=username.strip().lower()
    if not 2<=len(username)<=60 or not all(i.isalnum() or i in '._-' for i in username):raise ValueError('Choose a simple username (2–60 characters).')
    if not 12<=len(password)<=200:raise ValueError('Use a password of 12–200 characters.')
    if role not in ('ADMIN','CASHIER'):raise ValueError('Unknown role.')
    if role=='ADMIN':branch=None
    elif not Branch.objects.filter(pk=branch,pilot_enabled=True,active=True,company__active=True).exists():raise ValueError('Choose an operational cashier branch.')
    if User.objects.filter(username=username).exists():raise Conflict('That username exists.')
    u=User(username=username)
    validate_password(password,u)
    u.set_password(password);u.save()
    Profile.objects.create(user=u,role=role,branch_id=branch)
    log(actor or username,'account_created',f'Created {role} account {username}.')
    return u

@transaction.atomic
def update_product(user,sku,name,category,uom,unit_price,active=True):
    admin(user);lock_pilot()
    sku=clean_text(sku,'SKU',32).upper()
    if not all(c.isalnum() or c in '-_' for c in sku):raise ValueError('SKU must use letters, numbers, hyphens or underscores.')
    name=clean_text(name,'Name');category=clean_text(category,'Category')
    if uom not in ('PCS','KG'):raise ValueError('Unit must be PCS or KG.')
    existing=Product.objects.filter(pk=sku).first()
    if existing and existing.uom!=uom:raise Conflict('Existing SKU unit cannot be changed. Create a new SKU.')
    from .catalog import legacy_item,category_for
    if existing:
        if not existing.pilot_enabled:raise Conflict('Use Item & SKU master for reference SKUs.')
        if active and not existing.item.active:raise Conflict('Activate the parent item first.')
        item=existing.item
        if category!=existing.category:
            if item.skus.exclude(pk=sku).exists():raise Conflict('Edit the shared item category in Item & SKU master.')
            item.category=category_for(category);item.save(update_fields=['category'])
    else:item=legacy_item(sku,name,category,uom)
    Product.objects.update_or_create(sku=sku,defaults={'name':name,'category':category,'uom':uom,'unit_price':price(unit_price),'active':active,'item':item,'pilot_enabled':True,'retail_uom':uom})
    for branch in Branch.objects.filter(pilot_enabled=True,active=True,company__active=True):Stock.objects.get_or_create(branch=branch,product_id=sku)
    log(user['username'],'product_saved',f'Product {sku} saved.')

def get_receipt(r):
    return {'id':r.id,'branch':r.branch_id,'actor':r.actor,'created_at':r.created_at,'sale_day':r.sale_day,'method':r.method,'total':r.total,'status':r.status,'reversed_at':r.reversed_at,'reverse_reason':r.reverse_reason,'return_disposition':r.return_disposition,'number':f'PILOT-{r.branch_id}-{r.id:06d}','items':[{'sku':i.product_id,'name':i.name,'uom':i.uom,'qty':i.qty,'unit_price':i.unit_price,'amount':i.amount} for i in r.items.all()]}
def receipt(user,sale_id):
    r=Sale.objects.filter(pk=sale_id).prefetch_related('items').first()
    if not r:raise Missing('Receipt not found.')
    authorize(user,r.branch_id)
    return get_receipt(r)

def state(user,branch):
    authorize(user,branch)
    if not Branch.objects.filter(pk=branch).exists():raise Missing('Unknown branch.')
    branches=list(branches_for(user).values('code','name'))
    products=[{'sku':s.product_id,'name':s.product.name,'category':s.product.category,'uom':s.product.uom,'unit_price':s.product.unit_price,'active':s.product.active,'qty':s.qty} for s in Stock.objects.filter(branch_id=branch).select_related('product').order_by('product__category','product__name')]
    stats=[];day=timezone.localdate()
    for b in branches:
        summary=Sale.objects.filter(branch_id=b['code'],sale_day=day,status='posted').aggregate(receipts=Count('id'),sales=Sum('total',default=0))
        stats.append({**b,**summary,'low_stock':Stock.objects.filter(branch_id=b['code'],product__active=True,qty__lt=5000).count()})
    movements=[{'id':m.id,'at':m.at,'actor':m.actor,'branch':m.branch_id,'sku':m.product_id,'qty_change':m.qty_change,'kind':m.kind,'reference':m.reference,'note':m.note} for m in Movement.objects.filter(branch_id=branch).order_by('-id')[:100]]
    return {'branch':branch,'branches':branches,'products':products,'sales':[get_receipt(r) for r in Sale.objects.filter(branch_id=branch).prefetch_related('items').order_by('-id')[:100]],'movements':movements,'stats':stats,'day':day,'mode':'training_pilot','audit':list(Audit.objects.order_by('-id').values()[:100]) if user['role']=='ADMIN' else []}

@transaction.atomic
def checkout(user,branch,method,lines,key):
    authorize(user,branch);lock_pilot()
    if method not in ('CASH','UPI','CARD'):raise ValueError('Invalid recorded tender.')
    if not lines or len(lines)>100 or len({i['sku'] for i in lines})!=len(lines):raise ValueError('A bill needs 1–100 distinct product lines.')
    if not Branch.objects.filter(pk=branch).exists():raise Missing('Unknown branch.')
    fingerprint=hashlib.sha256(json.dumps([branch,method,sorted(lines,key=lambda x:x['sku'])],sort_keys=True).encode()).hexdigest()
    prior=Sale.objects.filter(request_key=key).first()
    if prior:
        if prior.actor!=user['username'] or prior.branch_id!=branch or prior.request_hash!=fingerprint:raise Conflict('Request key already used for another bill.')
        return get_receipt(prior)
    order=[];total=0
    for line in sorted(lines,key=lambda x:x['sku']):
        s=Stock.objects.filter(product_id=line['sku'],branch_id=branch,product__active=True,product__pilot_enabled=True).select_related('product').first()
        if not s:raise ValueError('Product unavailable.')
        p=s.product;q=quantity(line['quantity'],p.uom)
        if line['expected_unit_price']!=p.unit_price:raise Conflict('Product price changed. Refresh the cart.')
        if q>s.qty:raise Conflict(f'Insufficient stock for {p.sku}.')
        amount=line_amount(p.unit_price,q)
        if amount<=0:raise ValueError('Line amount must be positive.')
        total+=amount;order.append((p,q,amount))
        if total>100000000:raise ValueError('Training bill limit is ₹10 lakh.')
    r=Sale.objects.create(branch_id=branch,actor=user['username'],sale_day=timezone.localdate(),method=method,total=total,request_key=key,request_hash=fingerprint)
    for p,q,amount in order:
        SaleItem.objects.create(sale=r,product=p,name=p.name,uom=p.uom,qty=q,unit_price=p.unit_price,amount=amount)
        move(user['username'],branch,p.sku,-q,'sale',f'SALE-{r.id}','Practice billing')
    log(user['username'],'sale_posted',f'Pilot sale {r.id}, branch {branch}.')
    return get_receipt(r)

@transaction.atomic
def receive(user,branch,sku,raw_qty,ref):
    admin(user);lock_pilot();ref=clean_text(ref,'Delivery reference')
    p=Product.objects.filter(pk=sku,active=True,pilot_enabled=True).first()
    if not p:raise Missing('Product unavailable.')
    if Movement.objects.filter(branch_id=branch,product_id=sku,kind='receipt',reference=ref).exists():raise Conflict('Receipt reference already used for this branch and SKU.')
    move(user['username'],branch,sku,quantity(raw_qty,p.uom),'receipt',ref,'Manual goods receipt')
    log(user['username'],'stock_received',f'Receipt {ref}: {sku} at {branch}.')

@transaction.atomic
def transfer(user,source,dest,sku,raw_qty,ref):
    admin(user);lock_pilot();ref=clean_text(ref,'Transfer reference')
    if source==dest:raise ValueError('Choose different branches.')
    p=Product.objects.filter(pk=sku,active=True,pilot_enabled=True).first()
    if not p:raise Missing('Product unavailable.')
    if Movement.objects.filter(kind='transfer_out',reference=ref).exists():raise Conflict('Transfer reference already used.')
    q=quantity(raw_qty,p.uom)
    move(user['username'],source,sku,-q,'transfer_out',ref,'Immediate simulated transfer')
    move(user['username'],dest,sku,q,'transfer_in',ref,'Immediate simulated transfer')
    log(user['username'],'stock_transfer',f'{ref}: {sku} from {source} to {dest}.')

@transaction.atomic
def reverse(user,sale_id,reason,disposition):
    admin(user);lock_pilot();reason=clean_text(reason,'Reason',250)
    if disposition not in ('discard','restock'):raise ValueError('Choose return disposition.')
    r=Sale.objects.filter(pk=sale_id).first()
    if not r:raise Missing('Receipt not found.')
    if r.status!='posted':raise Conflict('Receipt already reversed.')
    if disposition=='restock':
        for i in r.items.all():move(user['username'],r.branch_id,i.product_id,i.qty,'reversal_restock',f'SALE-{r.id}',reason)
    r.status='reversed';r.reversed_at=timezone.now();r.reverse_reason=reason;r.return_disposition=disposition
    r.save(update_fields=['status','reversed_at','reverse_reason','return_disposition'])
    log(user['username'],'sale_reversed',f'Pilot sale {r.id}: {disposition}; no payment processed.')
    return get_receipt(r)
