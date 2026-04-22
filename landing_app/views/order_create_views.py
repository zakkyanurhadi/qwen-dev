from django.views.generic import View
from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.db import transaction
from django.urls import reverse
from urllib.parse import urlencode
from panel_admin.models import (
    CartItem,
    Order,
    OrderItem,
    Address,
    Payment,
    SellerPaymentMethodSetting,
    SellerBankAccount,
)
from panel_admin.services.order_service import OrderService
from panel_admin.services.payment_service import PaymentService
from landing_app.cart_helpers import get_active_cart


class OrderCreateView(LoginRequiredMixin, View):
    login_url = '/auth/login/'

    @staticmethod
    def _normalize_payment_method(raw_value):
        value = str(raw_value or '').strip().lower()
        if value.startswith('bank_transfer'):
            return 'bank_transfer'
        if value == 'qris':
            return 'qris'
        return 'bank_transfer'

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

    @staticmethod
    def _build_checkout_redirect_url(selected_item_ids, store_name=''):
        checkout_url = reverse('landing_app:checkout')
        query_parts = []

        if store_name:
            query_parts.append(('store', store_name))
        for item_id in selected_item_ids:
            query_parts.append(('items', str(item_id)))

        if not query_parts:
            return checkout_url

        return f"{checkout_url}?{urlencode(query_parts, doseq=True)}"
    
    def post(self, request, *args, **kwargs):
        address_id = request.POST.get('address_id')
        payment_method = self._normalize_payment_method(request.POST.get('payment_method', 'bank_transfer'))
        notes = request.POST.get('notes', '')
        shipping_cost_raw = request.POST.get('shipping_cost', '0')
        courier_name = request.POST.get('courier_name', '')
        courier_service = request.POST.get('courier_service', '')

        try:
            shipping_cost = int(shipping_cost_raw)
        except (ValueError, TypeError):
            shipping_cost = 0
        
        # Get cart
        cart = get_active_cart(request, create=False, consolidate=True)
        if not cart:
            messages.error(request, 'Keranjang belanja tidak ditemukan.')
            return redirect('landing_app:cart')
        
        if cart.total_items == 0:
            messages.warning(request, 'Keranjang belanja Anda kosong.')
            return redirect('landing_app:cart')
        
        # Get selected item IDs
        selected_item_ids = self._parse_selected_item_ids(request.POST.getlist('selected_items'))
        if not selected_item_ids:
            messages.warning(request, 'Pilih minimal satu produk di keranjang untuk checkout.')
            return redirect('landing_app:cart')

        cart_items_qs = cart.items.select_related('product', 'product__seller').prefetch_related('product__images')
        cart_items = list(cart_items_qs.filter(id__in=selected_item_ids))
        if not cart_items:
            messages.error(request, 'Produk checkout tidak valid atau sudah tidak tersedia.')
            return redirect('landing_app:cart')

        if len(cart_items) != len(selected_item_ids):
            messages.error(request, 'Sebagian produk checkout tidak valid. Silakan pilih ulang dari keranjang.')
            return redirect('landing_app:cart')

        selected_store_name = ''
        first_seller = cart_items[0].product.seller
        if hasattr(first_seller, 'store') and first_seller.store:
            selected_store_name = first_seller.store.name

        checkout_redirect_url = self._build_checkout_redirect_url(selected_item_ids, selected_store_name)

        if shipping_cost <= 0 or not str(courier_name).strip() or not str(courier_service).strip():
            messages.error(request, 'Silakan pilih layanan kurir terlebih dahulu sebelum melanjutkan pembayaran.')
            return redirect(checkout_redirect_url)

        seller_ids = {item.product.seller_id for item in cart_items}
        if len(seller_ids) > 1:
            messages.error(request, 'Checkout hanya bisa untuk satu toko. Silakan pilih produk dari satu toko.')
            return redirect('landing_app:cart')
        
        # Get address
        if address_id:
            address = get_object_or_404(Address, id=address_id, user=request.user)
        else:
            # Create new address from form
            address_data = {
                'user': request.user,
                'label': request.POST.get('address_label', 'Rumah'),
                'recipient_name': request.POST.get('recipient_name'),
                'recipient_phone': request.POST.get('recipient_phone'),
                'address': request.POST.get('address'),
                'city': request.POST.get('city', '').strip(),
                'sub_district': (
                    request.POST.get('sub_district', '').strip()
                    or request.POST.get('district', '').strip()
                ),
                'village': request.POST.get('village', '').strip(),
                'province': request.POST.get('province', '').strip(),
                'postal_code': request.POST.get('postal_code', '').strip(),
                'is_default': request.POST.get('is_default') == 'on',
            }
            address = Address.objects.create(**address_data)
        
        # Group selected cart items by seller
        seller_groups = {}
        
        for item in cart_items:
            seller_id = item.product.seller.id
            if seller_id not in seller_groups:
                seller_groups[seller_id] = {
                    'seller': item.product.seller,
                    'items': [],
                    'subtotal': 0
                }
            seller_groups[seller_id]['items'].append(item)
            seller_groups[seller_id]['subtotal'] += item.total
        
        # Create orders for each seller
        orders = []
        try:
            with transaction.atomic():
                for index, seller_data in enumerate(seller_groups.values()):
                    order_shipping_cost = shipping_cost if index == 0 else 0
                    courier_display = courier_name
                    if courier_name and courier_service:
                        courier_display = f"{courier_name.upper()} - {courier_service}"

                    order = OrderService.create_order(
                        buyer=request.user,
                        seller=seller_data['seller'],
                        items=seller_data['items'],
                        address=address,
                        notes=notes,
                        shipping_cost=order_shipping_cost,
                        courier=courier_display,
                    )
                    orders.append(order)
                
                # Clear cart
                cart.items.filter(id__in=selected_item_ids).delete()
        
        except Exception as e:
            messages.error(request, f'Terjadi kesalahan: {str(e)}')
            return redirect(checkout_redirect_url)
        
        # Create payment for the first order (simplified)
        if orders:
            main_order = orders[0]

            payment_settings = SellerPaymentMethodSetting.objects.filter(seller=main_order.seller).first()
            has_active_bank_account = (
                SellerBankAccount.objects.filter(seller=main_order.seller, is_active=True)
                .exclude(account_number='')
                .exclude(account_holder='')
                .exists()
            )
            bank_transfer_enabled = payment_settings.bank_transfer_enabled if payment_settings else True
            qris_enabled = bool(payment_settings and payment_settings.qris_enabled)

            allowed_methods = []
            if bank_transfer_enabled and has_active_bank_account:
                allowed_methods.append('bank_transfer')
            if qris_enabled:
                allowed_methods.append('qris')

            if not allowed_methods:
                messages.error(request, 'Metode pembayaran toko ini belum tersedia. Silakan hubungi seller.')
                return redirect(checkout_redirect_url)

            if payment_method not in allowed_methods:
                payment_method = allowed_methods[0]
                messages.warning(request, 'Metode pembayaran dipilih ulang sesuai pengaturan toko.')

            payment = PaymentService.create_payment(main_order, payment_method)
            
            messages.success(request, 'Pesanan berhasil dibuat! Silakan lakukan pembayaran.')
            return redirect('landing_app:payment', order_number=main_order.order_number)
        
        messages.success(request, 'Pesanan berhasil dibuat!')
        return redirect('landing_app:order_history')
