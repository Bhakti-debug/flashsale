import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from sales.models import FlashSale, Order
from sales.serializers import OrderSerializer

class NaivePurchaseAPIView(APIView):
    """
    Naive baseline purchase view without transaction.atomic() or select_for_update().
    This implements standard read-check-write logic with a classic race condition gap.
    Used exclusively in evals to prove the benchmark can detect overselling.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, sale_id):
        try:
            # Naive read without row lock or transaction
            sale = FlashSale.objects.get(id=sale_id, is_active=True)

            now = timezone.now()
            if not (sale.start_time <= now <= sale.end_time):
                return Response({'error': 'Sale has ended'}, status=status.HTTP_400_BAD_REQUEST)

            # Check-then-act gap: multiple concurrent threads can evaluate this before any save()
            if sale.remaining_stock <= 0:
                return Response({'error': 'Sold out'}, status=status.HTTP_400_BAD_REQUEST)

            if Order.objects.filter(user=request.user, flash_sale=sale, status='confirmed').exists():
                return Response({'error': 'Already purchased'}, status=status.HTTP_400_BAD_REQUEST)

            # Naive decrement without F() expression or DB-level lock
            sale.remaining_stock = sale.remaining_stock - 1
            sale.save(update_fields=['remaining_stock'])

            order = Order.objects.create(
                user=request.user,
                flash_sale=sale,
                quantity=1,
                total_price=sale.sale_price,
                status='confirmed'
            )

            return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

        except FlashSale.DoesNotExist:
            return Response({'error': 'Sale not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
