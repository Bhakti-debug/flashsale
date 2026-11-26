from django.test import TestCase
from django.utils import timezone
from django.core.cache import cache
from .models import Product, FlashSale
from rest_framework.test import APIClient
from rest_framework import status
import datetime

class FlashSaleTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(name="Test Phone", original_price=1000.00)

    def test_remaining_stock_auto_initialization(self):
        start_time = timezone.now()
        end_time = start_time + datetime.timedelta(days=1)
        
        sale = FlashSale.objects.create(
            product=self.product,
            sale_price=800.00,
            total_stock=50,
            start_time=start_time,
            end_time=end_time,
            is_active=True
        )
        
        self.assertEqual(sale.remaining_stock, 50, "remaining_stock should auto-populate from total_stock")


class APIThrottlingTests(TestCase):
    def setUp(self):
        # Clear throttle cache so counts don't bleed between test runs
        cache.clear()

    def test_anonymous_throttling(self):
        from unittest.mock import patch
        # Patch get_rate directly so DRF's internal settings cache doesn't interfere
        with patch('rest_framework.throttling.AnonRateThrottle.get_rate', return_value='3/min'):
            client = APIClient()
            # First 3 requests must succeed under the 3/min limit
            for i in range(3):
                response = client.get('/api/sales/')
                self.assertEqual(response.status_code, status.HTTP_200_OK)

            # 4th request should be throttled
            response = client.get('/api/sales/')
            self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
