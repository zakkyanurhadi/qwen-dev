import os
from decimal import Decimal, ROUND_HALF_UP

from django.views.generic import View
from django.shortcuts import render, redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from panel_admin.models import (
    CartItem,
    Address,
    SellerPaymentMethodSetting,
    SellerBankAccount,
)
from landing_app.cart_helpers import get_active_cart


class CheckoutView(LoginRequiredMixin, View):
    template_name = 'storefront/order/checkout.html'
    login_url = '/auth/login/'

    @staticmethod
    def _parse_selected_item_ids(raw_values):
        selected_item_ids = []
        for raw_value in raw_values:
            try:
                item_id = int(raw_value)
            except (TypeError, ValueError):
                continue

            if item_id not in selected_item_ids:
                selected_item_ids.append(item_id)

        return selected_item_ids
    
    def get(self, request, *args, **kwargs):
        cart = self.get_cart(request)
        
        if not cart or cart.total_items == 0:
            messages.warning(request, 'Keranjang belanja Anda kosong.')
            return redirect('landing_app:cart')
        
        selected_item_ids = self._parse_selected_item_ids(request.GET.getlist('items'))
        if not selected_item_ids:
            messages.warning(request, 'Pilih minimal satu produk di keranjang untuk checkout.')
            return redirect('landing_app:cart')

        # Check if store filter is provided (for single-store checkout)
        store_filter = (request.GET.get('store') or '').strip()

        cart_items = cart.items.select_related(
            'product',
            'product__seller',
            'product__seller__store',
        ).prefetch_related('product__images')

        if store_filter:
            # Filter items by selected store only
            cart_items = cart_items.filter(product__seller__store__name=store_filter)

        cart_items = cart_items.filter(id__in=selected_item_ids)
        if not cart_items.exists():
            messages.warning(request, 'Produk checkout tidak valid. Silakan pilih ulang dari keranjang.')
            return redirect('landing_app:cart')
        
        addresses = request.user.addresses.all()
        default_address = addresses.filter(is_default=True).first()
        shipping_cost = 0
        
        # Calculate total for filtered items only
        total_price = sum(item.subtotal for item in cart_items)

        ppn = int((Decimal(total_price) * Decimal('0.11')).quantize(Decimal('1'), rounding=ROUND_HALF_UP))

        # Calculate total weight from cart items (in grams)
        total_weight = sum(
            (item.product.weight or 0) * item.quantity
            for item in cart_items
        )
        # Fallback: minimum 200g if all weights are 0
        if total_weight <= 0:
            total_weight = max(sum(item.quantity for item in cart_items) * 200, 200)

        # Store / Toko info for display and as shipping origin
        # Get seller from first item to determine origin
        seller = None
        if cart_items.exists():
            seller = cart_items.first().product.seller
        
        # Default store info (as fallback)
        store_info = {
            'city_id': os.getenv('STORE_CITY_ID', '501'),
            'city_name': os.getenv('STORE_CITY_NAME', 'Kabupaten Sleman'),
            'province': os.getenv('STORE_PROVINCE', 'DI Yogyakarta'),
            'address': os.getenv('STORE_ADDRESS', 'JL. Cangkringan Indah 1 No.17, KarangSari, Wedomartani, Kec. Ngemplak, Kabupaten Sleman'),
            'postal_code': os.getenv('STORE_POSTAL_CODE', '55584'),
            'phone': os.getenv('STORE_PHONE', '081234567890'),
        }

        if seller:
            store_addr = Address.objects.filter(user=seller, label='Alamat Toko').first()
            if store_addr:
                store_info.update({
                    'city_name': store_addr.city,
                    'province': store_addr.province,
                    'address': store_addr.address,
                    'postal_code': store_addr.postal_code,
                    'phone': seller.phone or store_addr.recipient_phone or store_info['phone'],
                })
                # Note: city_id still needs mapping for RajaOngkir calculate cost
                # For now, we continue using the provided city_id or fallback
                # but the DISPLAY will be correct from DB.

        payment_settings = (
            SellerPaymentMethodSetting.objects.filter(seller=seller).first()
            if seller
            else None
        )
        active_bank_accounts = SellerBankAccount.objects.none()
        if seller:
            active_bank_accounts = (
                SellerBankAccount.objects.filter(seller=seller, is_active=True)
                .exclude(account_number='')
                .exclude(account_holder='')
            )

        bank_transfer_enabled = payment_settings.bank_transfer_enabled if payment_settings else True
        bank_transfer_available = bool(seller and bank_transfer_enabled and active_bank_accounts.exists())
        qris_available = bool(payment_settings and payment_settings.qris_enabled)

        payment_methods = []
        if bank_transfer_available:
            payment_methods.append({
                'value': 'bank_transfer',
                'label': 'Transfer Bank',
                'description': 'Transfer manual ke rekening virtual',
                'icon': 'fas fa-university',
            })
        if qris_available:
            payment_methods.append({
                'value': 'qris',
                'label': 'QRIS',
                'description': 'Scan QR dari e-wallet atau m-banking',
                'icon': 'fas fa-qrcode',
            })

        selected_payment_method = (request.GET.get('payment_method') or '').strip().lower()
        payment_values = {method['value'] for method in payment_methods}
        if selected_payment_method not in payment_values:
            selected_payment_method = payment_methods[0]['value'] if payment_methods else ''

        selected_payment_method_label = next(
            (method['label'] for method in payment_methods if method['value'] == selected_payment_method),
            'Belum tersedia',
        )
        
        context = {
            'cart': cart,
            'cart_items': cart_items,
            'items': cart_items,
            'selected_item_ids': list(cart_items.values_list('id', flat=True)),
            'selected_store': store_filter,
            'addresses': addresses,
            'default_address': default_address,
            'total_price': total_price,
            'shipping_cost': shipping_cost,
            'ppn': ppn,
            'grand_total': total_price + shipping_cost + ppn,
            'total_weight': int(total_weight),
            'store_info': store_info,
            'payment_methods': payment_methods,
            'selected_payment_method': selected_payment_method,
            'selected_payment_method_label': selected_payment_method_label,
            'qris_available': qris_available,
            'bank_transfer_available': bank_transfer_available,
        }
        return render(request, self.template_name, context)
    
    def get_cart(self, request):
        return get_active_cart(request, create=False, consolidate=True)
