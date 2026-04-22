from django.views.generic import View
from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from panel_admin.helper import json_response
from panel_admin.models import CartItem


class RemoveCartView(View):
    def post(self, request, item_id, *args, **kwargs):
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        cart_item = get_object_or_404(CartItem, id=item_id)
        
        # Verify cart ownership
        if request.user.is_authenticated:
            if cart_item.cart.user != request.user:
                if is_ajax:
                    return json_response({'success': False, 'message': 'Akses ditolak.'}, status=403)
                messages.error(request, 'Akses ditolak.')
                return redirect('landing_app:cart')
        else:
            session_id = request.session.session_key
            if cart_item.cart.session_id != session_id:
                if is_ajax:
                    return json_response({'success': False, 'message': 'Akses ditolak.'}, status=403)
                messages.error(request, 'Akses ditolak.')
                return redirect('landing_app:cart')
        
        cart = cart_item.cart
        cart_item.delete()
        
        # Handle AJAX request
        if is_ajax:
            return json_response({
                'success': True,
                'cart_total': float(cart.subtotal),
                'item_count': cart.total_items,
            })

        messages.success(request, 'Item telah dihapus dari keranjang.')
        
        return redirect('landing_app:cart')
