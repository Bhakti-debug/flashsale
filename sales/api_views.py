from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.db import transaction
from django.db.models import F
from django.core.cache import cache
from .models import FlashSale, Order
from .serializers import FlashSaleSerializer, OrderSerializer
from .tasks import send_order_confirmation, update_sale_analytics
from rest_framework.throttling import UserRateThrottle, AnonRateThrottle


class SaleListAPIView(APIView):

    def get(self, request):
        now = timezone.now()

        active_sales = cache.get('active_sales')

        if active_sales is None:
            active_sales = FlashSale.objects.filter(
                is_active=True,
                start_time__lte=now,
                end_time__gte=now,
                remaining_stock__gt=0
            ).select_related('product')

            cache.set('active_sales', active_sales, 30)

        serializer = FlashSaleSerializer(active_sales, many=True)
        return Response(serializer.data)


class SaleDetailAPIView(APIView):

    def get(self, request, sale_id):
        try:
            sale = FlashSale.objects.select_related('product').get(
                id=sale_id,
                is_active=True
            )
        except FlashSale.DoesNotExist:
            return Response(
                {'error': 'Sale not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = FlashSaleSerializer(sale)
        return Response(serializer.data)


class PurchaseAPIView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle, AnonRateThrottle]

    def post(self, request, sale_id):
        order = None
        try:
            with transaction.atomic():
                sale = FlashSale.objects.select_for_update().get(
                    id=sale_id,
                    is_active=True
                )

                now = timezone.now()
                if not (sale.start_time <= now <= sale.end_time):
                    return Response(
                        {'error': 'This sale has ended'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if sale.remaining_stock <= 0:
                    return Response(
                        {'error': 'Sold out'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if Order.objects.filter(
                    user=request.user,
                    flash_sale=sale,
                    status='confirmed'
                ).exists():
                    return Response(
                        {'error': 'Already purchased'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                updated_rows = FlashSale.objects.filter(
                    id=sale_id,
                    remaining_stock__gt=0
                ).update(
                    remaining_stock=F('remaining_stock') - 1
                )
                if updated_rows == 0:
                    return Response(
                        {'error': 'Sold out'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                order = Order.objects.create(
                    user=request.user,
                    flash_sale=sale,
                    quantity=1,
                    total_price=sale.sale_price,
                    status='confirmed'
                )

                # Invalidate cache — stock changed
                cache.delete('active_sales')

        except FlashSale.DoesNotExist:
            return Response(
                {'error': 'Sale not found'},
                status=status.HTTP_404_NOT_FOUND
            )

        except Exception as e:
            return Response(
                {'error': 'Purchase failed'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # Dispatch background tasks outside the transaction.
        # If Celery/Redis is not running, the purchase still succeeds.
        try:
            send_order_confirmation.delay(order.id)
            update_sale_analytics.delay(sale.id)
        except Exception:
            pass  # Broker unavailable — order is already saved, skip notifications

        serializer = OrderSerializer(order)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED
        )


class OrderListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orders = Order.objects.filter(
            user=request.user
        ).select_related(
            'flash_sale__product'
        ).order_by('-created_at')

        serializer = OrderSerializer(orders, many=True)
        return Response(serializer.data)