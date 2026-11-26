from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from django.db import transaction
from django.db.models import F
from .models import FlashSale,Order
from django.core.cache import cache
from .tasks import send_order_confirmation, update_sale_analytics

def home(request):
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
    
    
    context = {
        'active_sales': active_sales,
    }
    return render(request, 'home.html', context)


def sale_detail(request, sale_id):
    
    # Get the sale or return 404 if not found
    sale = get_object_or_404(FlashSale, id=sale_id, is_active=True)
    
    # Check if this user already bought this item
    already_purchased = False
    if request.user.is_authenticated:
        already_purchased = Order.objects.filter(
            user=request.user,
            flash_sale=sale,
            status='confirmed'
        ).exists()
    
    context = {
        'sale': sale,
        'already_purchased': already_purchased,
    }
    return render(request, 'sales/sale_detail.html', context)

@login_required
def purchase(request, sale_id):
    if request.method != 'POST':
        return redirect('sale_detail', sale_id=sale_id)

    try:
        with transaction.atomic():

            sale = FlashSale.objects.select_for_update().get(
                id=sale_id,
                is_active=True
            )

            now = timezone.now()
            if not (sale.start_time <= now <= sale.end_time):
                messages.error(request, "This sale has ended!")
                return redirect('sale_detail', sale_id=sale_id)

            if sale.remaining_stock <= 0:
                messages.error(request, "Sorry! Sold out!")
                return redirect('sale_detail', sale_id=sale_id)

            if Order.objects.filter(
                user=request.user,
                flash_sale=sale,
                status='confirmed'
            ).exists():
                messages.error(request, "You already purchased this item!")
                return redirect('sale_detail', sale_id=sale_id)

            updated_rows = FlashSale.objects.filter(
                id=sale_id,
                remaining_stock__gt=0
            ).update(
                remaining_stock=F('remaining_stock') - 1
            )
            if updated_rows == 0:
                messages.error(request, "Sorry! Sold out!")
                return redirect('sale_detail', sale_id=sale_id)

            order = Order.objects.create(
                user=request.user,
                flash_sale=sale,
                quantity=1,
                total_price=sale.sale_price,
                status='confirmed'
            )



            # Invalidate cache — stock changed
            cache.delete('active_sales')

            send_order_confirmation.delay(order.id)
            update_sale_analytics.delay(sale.id)

            messages.success(
                request,
                f"Purchase successful! Order #{order.id} confirmed!"
            )
            return redirect('order_confirmation', order_id=order.id)

    except FlashSale.DoesNotExist:
        messages.error(request, "Sale not found!")
        return redirect('home')

    except Exception as e:
        messages.error(request, "Purchase failed. Please try again.")
        return redirect('sale_detail', sale_id=sale_id)
    

@login_required
def order_confirmation(request, order_id):
    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )
    return render(request, 'sales/order_confirmation.html', {'order': order})

@login_required
def my_orders(request):
    orders = Order.objects.filter(
        user=request.user
    ).select_related(
        'flash_sale__product'
    ).order_by('-created_at')

    return render(request, 'sales/my_orders.html', {'orders': orders})

@login_required
def overselling_report(request):
    results = []
    overall_pass = True

    for sale in FlashSale.objects.all():
        orders = Order.objects.filter(flash_sale=sale, status='confirmed').count()
        total = sale.total_stock
        remaining = sale.remaining_stock
        summed = remaining + orders
        oversold = remaining < 0
        if oversold:
            overall_pass = False    
        results.append({
            'product': sale.product.name,
            'total': total,
            'remaining': remaining,
            'orders': orders,
            'sum': summed,
            'status': 'FAIL' if oversold else 'PASS',
        })

    context = {
        'results': results,
        'overall_pass': overall_pass,
        'products_tested': len(results),
        'passed': sum(1 for r in results if r['status'] == 'PASS'),
        'failed': sum(1 for r in results if r['status'] == 'FAIL'),
        'total_orders': sum(r['orders'] for r in results),
    }
    return render(request, 'sales/overselling_report.html', context)