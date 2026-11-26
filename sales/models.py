from django.db import models
from django.utils import timezone
from django.conf import settings 

class Product(models.Model):
    name            = models.CharField(max_length=200)
    description     = models.TextField(blank=True)
    original_price  = models.DecimalField(max_digits=10, decimal_places=2)
    image           = models.ImageField(upload_to='products/', blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name
    
    class Meta:
        ordering = ['-created_at']

class FlashSale(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE,  related_name='flash_sales')
    sale_price      = models.DecimalField(max_digits=10, decimal_places=2)
    total_stock     = models.PositiveIntegerField()
    remaining_stock = models.PositiveIntegerField()
    start_time      = models.DateTimeField()
    end_time        = models.DateTimeField()
    is_active       = models.BooleanField(default=False)
    created_at      = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self._state.adding and getattr(self, 'remaining_stock', None) is None:
            self.remaining_stock = self.total_stock
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.product.name} - Sale ({self.start_time})"
    
    @property
    def is_live(self):
        now = timezone.now()
        return self.is_active and self.start_time <= now <= self.end_time
    
    @property
    def stock_percentage(self):
        if self.total_stock == 0:
            return 0
        return (self.remaining_stock / self.total_stock) * 100
    
    @property
    def discount_percentage(self):
        if self.product.original_price == 0:
            return 0
        discount = self.product.original_price - self.sale_price
        return round((discount / self.product.original_price) * 100)
    
    class Meta:
        ordering = ['-start_time']
        indexes = [
            models.Index(fields=['start_time', 'end_time']),
            models.Index(fields=['is_active']),
        ]


class Order(models.Model):

    STATUS_CHOICES = [
        ('pending',   'Pending'),
        ('confirmed', 'Confirmed'),
        ('failed',    'Failed'),
    ]

    user        = models.ForeignKey(
                    settings.AUTH_USER_MODEL,
                    on_delete=models.CASCADE,
                    related_name='orders'
                )
    flash_sale  = models.ForeignKey(
                    FlashSale,
                    on_delete=models.CASCADE,
                    related_name='orders'
                )
    quantity    = models.PositiveIntegerField(default=1)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status      = models.CharField(
                    max_length=20,
                    choices=STATUS_CHOICES,
                    default='pending'
                )
    created_at  = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order #{self.id} — {self.user.username} — {self.status}"

    class Meta:
        ordering = ['-created_at']