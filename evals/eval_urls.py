from django.urls import path, include
from flashsale.urls import urlpatterns as base_urlpatterns
from evals.naive_view import NaivePurchaseAPIView

urlpatterns = list(base_urlpatterns) + [
    path('evals/sales/<int:sale_id>/naive-purchase/', NaivePurchaseAPIView.as_view(), name='eval_naive_purchase'),
]
