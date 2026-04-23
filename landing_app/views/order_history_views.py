from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import redirect
from panel_admin.models import Order

from .mobile_utils import get_template_for_device


class OrderHistoryView(LoginRequiredMixin, ListView):
    context_object_name = 'orders'
    paginate_by = 5
    login_url = '/auth/login/'

    STATUS_FILTER_GROUPS = {
        'waiting_confirmation': ['pending', 'confirmed'],
        'processed': ['processing', 'shipped'],
        'completed': ['delivered', 'refunded'],
        'cancelled': ['cancelled'],
    }

    STATUS_TABS = [
        ('', 'Semua'),
        ('waiting_confirmation', 'Menunggu Konfirmasi'),
        ('processed', 'Diproses'),
        ('completed', 'Selesai'),
        ('cancelled', 'Dibatalkan'),
    ]
    
    def get_queryset(self):
        queryset = Order.objects.filter(buyer=self.request.user).select_related(
            'seller', 'payment'
        ).prefetch_related('items', 'items__product')
        
        # Filter by status
        status = (self.request.GET.get('status') or '').strip()
        if status:
            grouped_statuses = self.STATUS_FILTER_GROUPS.get(status)
            if grouped_statuses:
                queryset = queryset.filter(status__in=grouped_statuses)
            else:
                queryset = queryset.filter(status=status)
        
        return queryset.order_by('-created_at')

    def _can_cancel_order(self, order):
        if order.status not in ['pending', 'confirmed']:
            return False

        payment = getattr(order, 'payment', None)
        if payment and payment.status == 'success':
            return False

        return True

    def _can_upload_proof(self, order):
        if order.status not in ['pending', 'confirmed']:
            return False

        payment = getattr(order, 'payment', None)
        if not payment:
            return False

        return payment.status == 'pending'

    def post(self, request, *args, **kwargs):
        action = (request.POST.get('action') or '').strip()
        order_number = (request.POST.get('order_number') or '').strip()

        if action != 'cancel_order' or not order_number:
            messages.error(request, 'Aksi pesanan tidak valid.')
            return redirect('landing_app:order_history')

        order = Order.objects.filter(
            buyer=request.user,
            order_number=order_number,
        ).select_related('payment').first()

        if not order:
            messages.error(request, 'Pesanan tidak ditemukan.')
            return redirect('landing_app:order_history')

        if not self._can_cancel_order(order):
            messages.error(request, 'Pesanan ini tidak dapat dibatalkan.')
            return redirect('landing_app:order_history')

        order.status = 'cancelled'
        if order.payment_status != 'paid':
            order.payment_status = 'failed'
            order.save(update_fields=['status', 'payment_status', 'updated_at'])
        else:
            order.save(update_fields=['status', 'updated_at'])

        payment = getattr(order, 'payment', None)
        if payment and payment.status == 'pending':
            payment.status = 'failed'
            payment.save(update_fields=['status'])

        messages.success(request, f'Pesanan {order.order_number} berhasil dibatalkan.')
        return redirect('landing_app:order_history')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for order in context['orders']:
            order.can_cancel = self._can_cancel_order(order)
            order.can_upload_proof = self._can_upload_proof(order)

        context['status_tabs'] = self.STATUS_TABS
        context['current_status'] = self.request.GET.get('status', '')
        return context

    def get_template_names(self):
        return [get_template_for_device(
            self.request,
            mobile_template='storefront/mobile/pesanan-saya-mobile.html',
            desktop_template='storefront/order/daftar-pesanan.html'
        )]
