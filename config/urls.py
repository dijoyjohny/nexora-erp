from django.urls import path
from operations import views as v
urlpatterns=[path('',v.home),path('api/session',v.Session.as_view()),path('api/setup',v.Setup.as_view()),path('api/login',v.Login.as_view()),path('api/logout',v.Logout.as_view()),path('api/state',v.State.as_view()),path('api/products',v.Products.as_view()),path('api/checkout',v.Checkout.as_view()),path('api/receipts/<int:sale_id>',v.Receipt.as_view()),path('api/receipts/<int:sale_id>/reverse',v.Reverse.as_view()),path('api/stock/receive',v.Receive.as_view()),path('api/stock/transfer',v.Transfer.as_view()),path('api/users',v.Users.as_view()),path('api/export.csv',v.Export.as_view()),path('api/brief',v.Brief.as_view()),path('api/plan',v.Plan.as_view())]
urlpatterns += [
    path('api/organization',v.Organization.as_view()),
    path('api/organization/<str:kind>',v.OrganizationRecord.as_view()),
    path('api/organization/<str:kind>/<str:identity>',v.OrganizationRecord.as_view()),
]

urlpatterns += [
    path('api/catalog',v.Catalog.as_view()),
    path('api/catalog/<str:kind>',v.CatalogRecord.as_view()),
    path('api/catalog/<str:kind>/<str:identity>',v.CatalogRecord.as_view()),
]
urlpatterns += [
    path('api/management-report',v.ManagementReport.as_view()),
    path('api/statement.csv',v.StatementExport.as_view()),
]
