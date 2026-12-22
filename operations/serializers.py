from rest_framework import serializers as s
class Login(s.Serializer):
    username=s.CharField(min_length=2,max_length=60)
    password=s.CharField(min_length=1,max_length=200,trim_whitespace=False,write_only=True)
class Account(Login):
    role=s.ChoiceField(choices=['ADMIN','CASHIER'])
    branch=s.CharField(max_length=16,required=False,allow_blank=True,allow_null=True)
class Product(s.Serializer):
    sku=s.CharField(max_length=32)
    name=s.CharField(max_length=100)
    category=s.CharField(max_length=100)
    uom=s.ChoiceField(choices=['PCS','KG'])
    unit_price=s.CharField(max_length=24)
    active=s.BooleanField(default=True)
class Line(s.Serializer):
    sku=s.CharField(max_length=32)
    quantity=s.CharField(max_length=24)
    expected_unit_price=s.IntegerField(min_value=1,max_value=100000000)
class Bill(s.Serializer):
    branch=s.CharField(max_length=16)
    method=s.ChoiceField(choices=['CASH','UPI','CARD'])
    lines=Line(many=True,min_length=1,max_length=100)
    key=s.CharField(min_length=12,max_length=100)
class GoodsReceipt(s.Serializer):
    branch=s.CharField(max_length=16)
    sku=s.CharField(max_length=32)
    quantity=s.CharField(max_length=24)
    reference=s.CharField(max_length=100)
class Transfer(s.Serializer):
    source=s.CharField(max_length=16)
    destination=s.CharField(max_length=16)
    sku=s.CharField(max_length=32)
    quantity=s.CharField(max_length=24)
    reference=s.CharField(max_length=100)
class Reversal(s.Serializer):
    reason=s.CharField(max_length=250)
    disposition=s.ChoiceField(choices=['discard','restock'])
class Plan(s.Serializer):
    sku=s.CharField(max_length=32)
    forecast_a=s.CharField(max_length=24)
    forecast_b=s.CharField(max_length=24)
    safety_a=s.CharField(max_length=24)
    safety_b=s.CharField(max_length=24)
    capacity=s.CharField(max_length=24)
