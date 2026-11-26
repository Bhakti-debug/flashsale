from django.contrib import admin
from .models import Product, FlashSale, Order

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display  = ['name', 'original_price', 'created_at']
    search_fields = ['name']

@admin.register(FlashSale)
class FlashSaleAdmin(admin.ModelAdmin):
    list_display  = ['product', 'sale_price', 'remaining_stock',
                     'total_stock', 'start_time', 'end_time', 'is_active']
    list_filter   = ['is_active']
    list_editable = ['is_active']    

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display  = ['id', 'user', 'flash_sale', 'quantity',
                     'total_price', 'status', 'created_at']
    list_filter   = ['status']
    search_fields = ['user__username']
