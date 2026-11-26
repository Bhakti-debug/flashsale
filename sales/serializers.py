from rest_framework import serializers
from .models import Product, FlashSale, Order


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Product
        fields = ['id', 'name', 'description', 'original_price']


class FlashSaleSerializer(serializers.ModelSerializer):
    product            = ProductSerializer(read_only=True)
    discount_percentage = serializers.SerializerMethodField()
    is_live            = serializers.SerializerMethodField()

    class Meta:
        model  = FlashSale
        fields = [
            'id',
            'product',
            'sale_price',
            'total_stock',
            'remaining_stock',
            'start_time',
            'end_time',
            'is_active',
            'discount_percentage',
            'is_live',
        ]

    def get_discount_percentage(self, obj):
        return obj.discount_percentage

    def get_is_live(self, obj):
        return obj.is_live


class OrderSerializer(serializers.ModelSerializer):
    product_name = serializers.SerializerMethodField()
    sale_price   = serializers.SerializerMethodField()

    class Meta:
        model  = Order
        fields = [
            'id',
            'product_name',
            'sale_price',
            'quantity',
            'total_price',
            'status',
            'created_at',
        ]

    def get_product_name(self, obj):
        return obj.flash_sale.product.name

    def get_sale_price(self, obj):
        return obj.flash_sale.sale_price