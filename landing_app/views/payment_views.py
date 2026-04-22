import logging

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.files.storage import default_storage
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.generic import TemplateView

from panel_admin.models import Order, SellerPaymentMethodSetting, SellerBankAccount
from panel_admin.services.payment_service import PaymentService


logger = logging.getLogger(__name__)


class PaymentView(LoginRequiredMixin, TemplateView):
    """Display payment method for an order"""
    template_name = 'storefront/payment.html'
    login_url = '/auth/login/'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        order_number = self.kwargs.get('order_number')
        order = get_object_or_404(
            Order.objects.select_related('seller', 'payment'),
            order_number=order_number,
            buyer=self.request.user,
        )
        
        # Get seller's payment settings
        seller = order.seller
        payment_settings = SellerPaymentMethodSetting.objects.filter(seller=seller).first()

        # Prioritise active+valid seller bank accounts. If empty, fallback to any valid account.
        bank_accounts = SellerBankAccount.objects.filter(
            seller=seller,
            is_active=True,
        ).exclude(account_number='').exclude(account_holder='')
        if not bank_accounts.exists():
            bank_accounts = SellerBankAccount.objects.filter(seller=seller).exclude(account_number='').exclude(account_holder='')

        bank_transfer_enabled = payment_settings.bank_transfer_enabled if payment_settings else True
        bank_transfer_available = bool(bank_transfer_enabled and bank_accounts.exists())
        qris_available = bool(payment_settings and payment_settings.qris_enabled)

        allowed_methods = []
        if bank_transfer_available:
            allowed_methods.append('bank_transfer')
        if qris_available:
            allowed_methods.append('qris')

        raw_payment_method = (
            getattr(getattr(order, 'payment', None), 'payment_method', None)
            or self.request.GET.get('payment_method')
            or 'bank_transfer'
        )
        selected_payment_method = str(raw_payment_method or '').strip().lower()
        if selected_payment_method.startswith('bank_transfer'):
            selected_payment_method = 'bank_transfer'
        elif selected_payment_method != 'qris':
            selected_payment_method = 'bank_transfer'
        
        if allowed_methods and selected_payment_method not in allowed_methods:
            selected_payment_method = allowed_methods[0]
        elif not allowed_methods:
            selected_payment_method = 'bank_transfer'

        selected_bank = bank_accounts.filter(is_default=True).first() or bank_accounts.first()

        context['order'] = order
        context['seller'] = seller
        context['order_items'] = order.items.select_related('product').prefetch_related('product__images')
        context['payment_settings'] = payment_settings
        context['bank_accounts'] = bank_accounts
        context['qris_available'] = qris_available
        context['bank_transfer_available'] = bank_transfer_available
        context['active_payment_method'] = selected_payment_method
        context['selected_payment_method'] = selected_payment_method
        context['selected_bank'] = selected_bank
        context['subtotal'] = order.subtotal
        context['shipping_cost'] = order.shipping_cost
        context['ppn'] = max(int(order.total - order.subtotal - order.shipping_cost), 0)
        context['grand_total'] = order.total
        context['va_number'] = selected_bank.account_number if selected_bank else f'8808{order.order_number[-10:]}'
        context['page_title'] = f'Pembayaran - Pesanan #{order_number}'
        
        return context

    def post(self, request, *args, **kwargs):
        order_number = self.kwargs.get('order_number')
        order = get_object_or_404(Order, order_number=order_number, buyer=request.user)
        payment = getattr(order, 'payment', None)
        action = request.POST.get('action')
        payment_note = (request.POST.get('payment_note') or '').strip()
        payment_proof = request.FILES.get('payment_proof')
        is_ajax = (
            request.headers.get('X-Requested-With') == 'XMLHttpRequest'
            or request.POST.get('ajax') == '1'
        )

        def fail(message_text):
            if is_ajax:
                return JsonResponse({'success': False, 'message': message_text}, status=400)
            messages.error(request, message_text)
            return redirect('landing_app:payment', order_number=order.order_number)

        if not payment:
            return fail('Data pembayaran belum tersedia untuk pesanan ini.')

        if action == 'upload_confirm' and not payment_proof:
            return fail('Pilih file bukti pembayaran terlebih dahulu.')

        try:
            notes_to_append = []
            if payment_note:
                notes_to_append.append(f'Catatan pembayaran buyer: {payment_note}')

            if payment_proof:
                content_type = (payment_proof.content_type or '').lower()
                file_name_lower = (payment_proof.name or '').lower()
                allowed_ext = ('.jpg', '.jpeg', '.png', '.webp')
                has_allowed_content_type = content_type.startswith('image/')
                has_allowed_extension = file_name_lower.endswith(allowed_ext)
                if not has_allowed_content_type and not has_allowed_extension:
                    return fail('Format bukti pembayaran harus gambar JPG, JPEG, PNG, atau WEBP.')

                if payment_proof.size > 5 * 1024 * 1024:
                    return fail('Ukuran file bukti pembayaran maksimal 5MB.')

                timestamp = timezone.now().strftime('%Y%m%d%H%M%S')
                file_name = f"payments/proofs/{order.order_number}_{timestamp}_{payment_proof.name}"
                stored_path = default_storage.save(file_name, payment_proof)
                notes_to_append.append(f'Bukti transfer: {default_storage.url(stored_path)}')

            if notes_to_append:
                existing = (order.notes or '').strip()
                addition = '\n'.join(notes_to_append)
                order.notes = f"{existing}\n{addition}".strip() if existing else addition
                order.save(update_fields=['notes', 'updated_at'])

            if payment.status != 'success':
                PaymentService.confirm_payment(payment)
                if payment_proof:
                    success_message = 'Bukti pembayaran berhasil diupload dan konfirmasi dikirim.'
                else:
                    success_message = 'Konfirmasi pembayaran berhasil dikirim.'
            else:
                success_message = 'Pembayaran untuk pesanan ini sudah terkonfirmasi.'
        except Exception as exc:
            logger.exception('Gagal memproses upload bukti pembayaran untuk order %s', order.order_number)
            return fail(f'Terjadi kesalahan saat memproses upload: {exc}')

        if is_ajax:
            return JsonResponse(
                {
                    'success': True,
                    'message': success_message,
                    'redirect_url': reverse('landing_app:order_history'),
                }
            )

        if payment.status != 'success':
            messages.success(request, success_message)
        else:
            messages.info(request, success_message)

        return redirect('landing_app:order_history')


from django.views.generic import View

class PaymentLandingRedirectView(LoginRequiredMixin, View):
    login_url = "/auth/login/"

    def get(self, request, *args, **kwargs):
        order = (
            Order.objects.filter(buyer=request.user)
            .select_related("payment")
            .order_by("-created_at")
            .first()
        )
        if order:
            return redirect("landing_app:payment", order_number=order.order_number)

        messages.info(request, "Belum ada pesanan untuk dibayar.")
        return redirect("landing_app:order_history")

__all__ = ['PaymentView', 'PaymentLandingRedirectView']
