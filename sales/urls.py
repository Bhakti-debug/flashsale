from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('sale/<int:sale_id>/', views.sale_detail,  name = 'sale_detail'),
    path('sale/<int:sale_id>/purchase/', views.purchase, name='purchase'),
    path('order/<int:order_id>/confirmation/', views.order_confirmation, name='order_confirmation'),
    path('orders/', views.my_orders, name='my_orders'),
    path('overselling-report/', views.overselling_report, name='overselling_report'),
]