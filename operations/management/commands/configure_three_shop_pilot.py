"""Opt-in conversion of the existing fictional two-shop pilot to three shops."""
from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from operations.models import PilotControl,Branch,PhysicalStore,Product,Stock,Item
from operations.catalog import legacy_item
from operations.domain import price
from operations.services import move,log
from .seed_pilot import SEED

# B01/B02 original balances remain unchanged. New stock is explicitly synthetic.
EXTRAS=[('P013','Plum cake','Cakes','350',20,18,22),('P014','Doughnut','Snacks','60',35,30,40),('P015','Chocolate brownie','Cakes','90',28,24,30)]
class Command(BaseCommand):
    help='Set up fictional Jubilee, Neyyattinkara and Kothamangalam pilot once.'
    @transaction.atomic
    def handle(self,*args,**kwargs):
        c=PilotControl.objects.select_for_update().get(pk=1)
        if c.three_shop_seeded:
            self.stdout.write('Three-shop pilot already configured. Existing stock and accounts unchanged.');return
        if not c.seeded:raise CommandError('Initialize practice database first.')
        branches={b.code:b for b in Branch.objects.filter(pilot_enabled=True)}
        if set(branches)!=set(('B01','B02')):raise CommandError('Expected only the original B01/B02 operational pilot branches; no changes made.')
        for code,old,new in [('B01','Pilot shop A','Jubilee'),('B02','Pilot shop B','Neyyattinkara')]:
            b=branches[code]
            if b.name not in (old,new) or b.company_id!='PILOT' or not (b.active and b.company.active):
                raise CommandError(f'{code} differs from the expected practice branch. Review manually before enabling this pilot.')
            if Branch.objects.filter(company_id='PILOT',name__iexact=new).exclude(pk=code).exists():
                raise CommandError(f'Branch name {new} already exists.')
        if Branch.objects.filter(pk='B03').exists() or Branch.objects.filter(company_id='PILOT',name__iexact='Kothamangalam').exists():
            raise CommandError('B03 or Kothamangalam already exists. No records overwritten.')
        for sku,*rest in EXTRAS:
            if Product.objects.filter(pk=sku).exists() or Item.objects.filter(pk=sku).exists():
                raise CommandError(f'{sku} already exists; review the custom catalog before adding demo products.')
        for code,new in [('B01','Jubilee'),('B02','Neyyattinkara')]:
            b=branches[code];b.name=new;b.save(update_fields=['name'])
        Branch.objects.create(code='B03',name='Kothamangalam',company_id='PILOT',pilot_enabled=True)
        PhysicalStore.objects.create(branch_id='B03',code='MAIN',name='Main store (reference)')
        initial={sku:max(a,b) for sku,name,cat,uom,p,a,b in SEED}
        for p in Product.objects.filter(pilot_enabled=True).order_by('sku'):
            Stock.objects.create(branch_id='B03',product=p)
            qty=initial.get(p.sku,0) if p.active else 0
            if qty:move('seed','B03',p.sku,qty*1000,'opening','THREE-SHOP-INITIAL','Fictional opening balance for new practice shop')
        for sku,name,cat,rate,a,b,k in EXTRAS:
            p=Product.objects.create(sku=sku,name=name,category=cat,uom='PCS',retail_uom='PCS',unit_price=price(rate),pilot_enabled=True,item=legacy_item(sku,name,cat,'PCS'))
            for branch,q in zip(('B01','B02','B03'),(a,b,k)):
                Stock.objects.create(branch_id=branch,product=p)
                move('seed',branch,sku,q*1000,'opening','THREE-SHOP-INITIAL','Fictional opening balance for new practice SKU')
        c.three_shop_seeded=True;c.save(update_fields=['three_shop_seeded'])
        log('seed','three_shop_configured','B01 renamed Jubilee; B02 Neyyattinkara; B03 Kothamangalam created. New fictional stock only.')
        self.stdout.write(self.style.SUCCESS('Three fictional shops configured, including 15 standard practice SKUs. Prior receipts and balances retained.'))
