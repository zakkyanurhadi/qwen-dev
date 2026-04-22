from django.views.generic import View
from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from django.urls import reverse
from urllib.parse import urlencode
from panel_admin.helper import json_response
from panel_admin.models import CartItem, Product
from landing_app.cart_helpers import get_active_cart


class AddToCartView(View):
    def post(self, request, product_id=None, *args, **kwargs):
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        if not request.user.is_authenticated:
            next_url = (request.META.get('HTTP_REFERER') or request.get_full_path() or '/').strip()
            login_url = f"{reverse('landing_app:login')}?{urlencode({'next': next_url})}"

            if is_ajax:
                return json_response(
                    {
                        'status': 'error',
                        'message': 'Silakan login terlebih dahulu.',
                        'requires_login': True,
                        'login_url': login_url,
                    },
                    status=401,
                )

            return redirect(login_url)

        product_id = product_id or request.POST.get('product_id')
        product = get_object_or_404(Product, id=product_id, status='active')
        quantity = int(request.POST.get('quantity', 1))
        if quantity < 1:
            quantity = 1
        
        # Ambil cart aktif dengan konsolidasi jika ada cart duplikat.
        cart = get_active_cart(request, create=True, consolidate=True)
        
        # Get or create cart item
        cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product)
        
        if created:
            cart_item.quantity = quantity
        else:
            cart_item.quantity += quantity

        cart_item.save()

        if is_ajax:
            return json_response({
                'status': 'success',
                'message': f'{product.name} telah ditambahkan ke keranjang.',
                'cart_total': float(cart.subtotal),
                'item_count': cart.total_items,
            })

        messages.success(request, f'{product.name} telah ditambahkan ke keranjang.')
        
        # Redirect based on action
        action = request.POST.get('action', 'cart')
        if action == 'buy_now':
            store_name = ''
            if hasattr(product.seller, 'store') and product.seller.store:
                store_name = product.seller.store.name

            checkout_query = []
            if store_name:
                checkout_query.append(('store', store_name))
            checkout_query.append(('items', str(cart_item.id)))
            checkout_url = reverse('landing_app:checkout')
            return redirect(f"{checkout_url}?{urlencode(checkout_query, doseq=True)}")
        return redirect('landing_app:cart')
