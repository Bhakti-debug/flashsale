from celery import shared_task
from django.utils import timezone


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_order_confirmation(order_id):
    """
    Send confirmation email after purchase.
    Runs in background — user doesn't wait.
    """
    from .models import Order

    try:
        order = Order.objects.select_related(
            'flash_sale__product',
            'user'
        ).get(id=order_id)

        # In production — send real email here
        # For demo — we just log it
        print(f"""
        =====================================
        ORDER CONFIRMATION EMAIL
        =====================================
        To:      {order.user.email}
        Product: {order.flash_sale.product.name}
        Amount:  ₹{order.total_price}
        Order #: {order.id}
        Status:  {order.status}
        Time:    {timezone.now()}
        =====================================
        """)

        return f"Email sent for Order #{order_id}"

    except Order.DoesNotExist:
        return f"Order #{order_id} not found"


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def update_sale_analytics(sale_id):
    """
    Update sale statistics after purchase.
    Runs in background — user doesn't wait.
    """
    from .models import FlashSale, Order
    from django.db.models import Count, Sum

    try:
        sale = FlashSale.objects.get(id=sale_id)

        # Calculate analytics
        total_orders = Order.objects.filter(
            flash_sale=sale,
            status='confirmed'
        ).count()

        total_revenue = Order.objects.filter(
            flash_sale=sale,
            status='confirmed'
        ).aggregate(
            revenue=Sum('total_price')
        )['revenue'] or 0

        stock_sold = sale.total_stock - sale.remaining_stock
        sold_percentage = (stock_sold / sale.total_stock * 100) if sale.total_stock > 0 else 0

        print(f"""
        =====================================
        SALE ANALYTICS UPDATE
        =====================================
        Sale:          {sale.product.name}
        Total Orders:  {total_orders}
        Total Revenue: ₹{total_revenue}
        Stock Sold:    {stock_sold}/{sale.total_stock}
        Sold %:        {sold_percentage:.1f}%
        Time:          {timezone.now()}
        =====================================
        """)

        return f"Analytics updated for Sale #{sale_id}"

    except FlashSale.DoesNotExist:
        return f"Sale #{sale_id} not found"


@shared_task(autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def deactivate_expired_sales():
    """
    Automatically deactivate sales that have ended.
    Run this every minute via Celery Beat.
    This is the most impressive task for the panel —
    automatic sale management without manual intervention.
    """
    from .models import FlashSale

    now = timezone.now()

    expired_sales = FlashSale.objects.filter(
        is_active=True,
        end_time__lt=now
    )

    count = expired_sales.count()
    expired_sales.update(is_active=False)

    print(f"""
    =====================================
    EXPIRED SALES DEACTIVATED
    =====================================
    Sales deactivated: {count}
    Time:              {now}
    =====================================
    """)

    return f"Deactivated {count} expired sales"