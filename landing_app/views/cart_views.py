from django.views.generic import View
from django.shortcuts import render, redirect
from django.urls import reverse
from urllib.parse import urlencode
from landing_app.cart_helpers import get_active_cart


class CartView(View):
    template_name = 'storefront/cart/cart.html'
    
    def get(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            login_url = f"{reverse('landing_app:login')}?{urlencode({'next': request.get_full_path()})}"
            return redirect(login_url)

        cart = self.get_cart(request)
        cart_items = (
            cart.items.select_related('product', 'product__seller', 'product__seller__store').prefetch_related('product__images')
            if cart else []
        )
        
        # Group items by seller/store for single-store checkout feature
        stores_dict = {}
        for item in cart_items:
            seller = item.product.seller
            store_name = seller.store.name if hasattr(seller, 'store') and seller.store else str(seller)
            
            if store_name not in stores_dict:
                stores_dict[store_name] = {
                    'seller': seller,
                    'items': [],
                    'subtotal': 0
                }
            
            stores_dict[store_name]['items'].append(item)
            stores_dict[store_name]['subtotal'] += item.subtotal
        
        context = {
            'cart': cart,
            'cart_items': cart_items,
            'items': cart_items,
            'stores': stores_dict,
            'total_items': cart.total_items if cart else 0,
            'total_price': cart.subtotal if cart else 0,
        }
        return render(request, self.template_name, context)
    
    def get_cart(self, request):
        return get_active_cart(request, create=True, consolidate=True)
