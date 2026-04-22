from panel_admin.models import Category
from panel_admin.services.onboarding_service import get_seller_onboarding_status
from landing_app.cart_helpers import get_active_cart


def cart_context(request):
    """Add cart info to all templates"""
    cart_items_count = 0
    cart_total = 0
    
    cart = get_active_cart(request, create=False, consolidate=True)
    if cart:
        items = list(cart.items.select_related('product'))
        cart_items_count = sum(item.quantity for item in items)
        cart_total = sum(item.product.final_price * item.quantity for item in items)
    
    return {
        'cart_items_count': cart_items_count,
        'cart_total': cart_total,
    }


def categories_context(request):
    """Add categories to all templates"""
    categories = Category.objects.filter(is_active=True)
    return {
        'header_categories': categories[:6],
        'all_categories': categories,
    }


def dashboard_context(request):
    """Add dashboard context for sellers (used in dashboard templates)"""
    return get_seller_onboarding_status(request.user)
