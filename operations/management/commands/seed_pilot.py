from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from operations.models import PilotControl,Branch,Product,Stock,Company,PhysicalStore
from operations.domain import price
from operations.catalog import legacy_item
from operations.services import move,log
SEED=[
 ("P001","Chocolate cake","Cakes","PCS","650",18,15),
 ("P002","Fresh cream cake","Cakes","PCS","800",12,10),
 ("P003","Milk bread","Bread","PCS","45",55,45),
 ("P004","Whole wheat bread","Bread","PCS","70",30,35),
 ("P005","Banana chips 200 g","Snacks","PCS","120",40,25),
 ("P006","Butter cookies","Biscuits","PCS","180",32,28),
 ("P007","Veg puff","Snacks","PCS","30",65,60),
 ("P008","Chicken puff","Snacks","PCS","45",50,35),
 ("P009","Tea cake","Cakes","KG","520",10,7),
 ("P010","Assorted sweets","Sweets","KG","480",12,8),
 ("P011","Milk bun","Bread","PCS","25",60,70),
 ("P012","Water bottle 500 ml","Beverages","PCS","10",100,80),
]
class Command(BaseCommand):
    help='Initialize fictional two-branch training data once; safe to run again.'
    @transaction.atomic
    def handle(self,*args,**kwargs):
        PilotControl.objects.get_or_create(pk=1)
        c=PilotControl.objects.select_for_update().get(pk=1)
        if c.seeded:
            self.stdout.write('Pilot already initialized; stock unchanged.');return
        if Branch.objects.exists() or Product.objects.exists():raise CommandError('Refusing to seed over existing master data.')
        company,_=Company.objects.get_or_create(code='PILOT',defaults={'name':'NEXORA Practice Company'})
        Branch.objects.bulk_create([Branch(code='B01',name='Pilot shop A',company=company,pilot_enabled=True),Branch(code='B02',name='Pilot shop B',company=company,pilot_enabled=True)])
        for code in ('B01','B02'):
            PhysicalStore.objects.get_or_create(branch_id=code,code='MAIN',defaults={'name':'Main store (reference)'})
        for sku,name,cat,uom,p,a,b in SEED:
            product=Product.objects.create(sku=sku,name=name,category=cat,uom=uom,unit_price=price(p),item=legacy_item(sku,name,cat,uom),pilot_enabled=True,retail_uom=uom)
            for branch,q in [('B01',a),('B02',b)]:
                Stock.objects.create(branch_id=branch,product=product)
                move('seed',branch,sku,q*1000,'opening','INITIAL','Fictional opening balance')
        c.seeded=True;c.save(update_fields=['seeded']);log('seed','initialized','Synthetic two-branch inventory initialized.')
        self.stdout.write(self.style.SUCCESS('Initialized two fictional branches and 12 products.'))
