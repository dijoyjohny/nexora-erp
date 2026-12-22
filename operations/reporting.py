"""Read-only pilot statements. Money in paise; quantity in thousandths of UOM."""
from datetime import date,timedelta
from collections import defaultdict
from django.db import transaction
from django.db.models import Sum,Count,Q
from django.utils import timezone
from .models import Sale,SaleItem,Movement,Stock
from . import services as svc
from intelligence.management_report import generate

def dates(start,end):
    today=timezone.localdate()
    try:
        a=date.fromisoformat(start) if start else today
        b=date.fromisoformat(end) if end else today
    except (ValueError,TypeError):raise ValueError('Use valid ISO calendar dates.')
    if b<a or b>today or (b-a).days>365:raise ValueError('Select up to 366 days ending on or before today.')
    return a,b

@transaction.atomic
def statement(user,requested='all',start=None,end=None):
    a,b=dates(start,end)
    svc.lock_pilot()  # snapshot consistent with all serialized pilot writes.
    allowed=list(svc.branches_for(user).values('code','name'))
    if user['role']!='ADMIN':
        if requested not in ('all',user['branch']):raise svc.Forbidden('This branch is outside your assigned access.')
        requested=user['branch']
    if requested!='all':
        svc.authorize(user,requested)
        allowed=[r for r in allowed if r['code']==requested]
    codes=[r['code'] for r in allowed]
    names={r['code']:r['name'] for r in allowed}
    query=Sale.objects.filter(branch_id__in=codes,sale_day__range=(a,b))
    posted=query.filter(status='posted')
    summary={r['branch_id']:r for r in posted.values('branch_id').annotate(sales=Sum('total'),receipts=Count('id'))}
    reversals={r['branch_id']:r for r in query.filter(status='reversed').values('branch_id').annotate(reversed=Count('id'),reversed_value=Sum('total'))}
    branch_rows=[{**r,'sales':summary.get(r['code'],{}).get('sales',0),'receipts':summary.get(r['code'],{}).get('receipts',0),'reversed':reversals.get(r['code'],{}).get('reversed',0),'reversed_value':reversals.get(r['code'],{}).get('reversed_value',0)} for r in allowed]
    totals={k:sum(r[k] for r in branch_rows) for k in ['sales','receipts','reversed','reversed_value']}
    tenders=[]
    for row in posted.values('branch_id','method').annotate(receipts=Count('id'),sales=Sum('total')).order_by('branch_id','method'):
        tenders.append({**row,'branch':names[row['branch_id']]})
    daily_raw={r['sale_day']:r for r in posted.values('sale_day').annotate(sales=Sum('total'),receipts=Count('id'))}
    daily=[]
    for i in range((b-a).days+1):
        day=a+timedelta(days=i);r=daily_raw.get(day,{})
        daily.append({'date':day,'sales':r.get('sales',0),'receipts':r.get('receipts',0)})
    stocks=list(Stock.objects.filter(branch_id__in=codes,product__pilot_enabled=True).select_related('product').order_by('branch_id','product_id'))
    sku_names={s.product_id:s.product.name for s in stocks}
    products=[]
    for r in SaleItem.objects.filter(sale__in=posted).values('product_id','uom').annotate(qty=Sum('qty'),sales=Sum('amount')).order_by('-sales','product_id'):
        products.append({'sku':r['product_id'],'name':sku_names.get(r['product_id'],r['product_id']),'uom':r['uom'],'qty':r['qty'],'sales':r['sales']})
    moves=Movement.objects.filter(branch_id__in=codes)
    opening={(r['branch_id'],r['product_id']):r['qty'] for r in moves.filter(at__date__lt=a).values('branch_id','product_id').annotate(qty=Sum('qty_change'))}
    movement_rows=moves.filter(at__date__range=(a,b)).values('branch_id','product_id','kind').annotate(qty=Sum('qty_change'))
    by_stock=defaultdict(dict)
    for r in movement_rows:by_stock[r['branch_id'],r['product_id']][r['kind']]=r['qty']
    inventory=[]
    for s in stocks:
        k=(s.branch_id,s.product_id);m=by_stock.get(k,{})
        o=opening.get(k,0);close=o+sum(m.values())
        inventory.append({'branch':names[s.branch_id],'branch_id':s.branch_id,'sku':s.product_id,'name':s.product.name,'uom':s.product.uom,'active':s.product.active,'opening':o,'opening_added':m.get('opening',0),'received':m.get('receipt',0),'transfer_in':m.get('transfer_in',0),'sold':-m.get('sale',0),'transfer_out':-m.get('transfer_out',0),'restocked':m.get('reversal_restock',0),'other':sum(v for key,v in m.items() if key not in ('opening','receipt','transfer_in','sale','transfer_out','reversal_restock')),'closing':close,'current':s.qty})
    recent=[{'id':s.id,'number':f'PILOT-{s.branch_id}-{s.id:06d}','branch':names[s.branch_id],'day':s.sale_day,'method':s.method,'total':s.total,'status':s.status,'actor':s.actor} for s in query.order_by('-sale_day','-id')[:200]]
    data={'mode':'training_only','scope':requested,'start':a,'end':b,'today':timezone.localdate(),'generated_at':timezone.now(),'branches':branch_rows,'totals':totals,'tenders':tenders,'daily':daily,'products':products,'inventory':inventory,'recent':recent,'receipt_total':query.count()}
    data['insights']=generate(data)
    return data
