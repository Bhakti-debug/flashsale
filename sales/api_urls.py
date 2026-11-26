from django.urls import path
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from . import api_views

urlpatterns = [
    # Sales endpoints
    path('sales/', api_views.SaleListAPIView.as_view(), name='api_sale_list'),
    path('sales/<int:sale_id>/', api_views.SaleDetailAPIView.as_view(), name='api_sale_detail'),
    path('sales/<int:sale_id>/purchase/', api_views.PurchaseAPIView.as_view(), name='api_purchase'),

    # Orders endpoint
    path('orders/', api_views.OrderListAPIView.as_view(), name='api_order_list'),

    # JWT Auth endpoints
    path('auth/login/', TokenObtainPairView.as_view(), name='api_login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='api_refresh'),
]