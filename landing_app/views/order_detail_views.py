from django.views.generic import DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404
from panel_admin.models import Order

from .mobile_utils import get_template_for_device


class OrderDetailView(LoginRequiredMixin, DetailView):
    context_object_name = 'order'
    slug_url_kwarg = 'order_number'
    slug_field = 'order_number'
    login_url = '/auth/login/'
    
    def get_queryset(self):
        return Order.objects.filter(buyer=self.request.user).select_related(
            'seller', 'payment'
        ).prefetch_related('items', 'items__product', 'product_reviews')
    
    def get_object(self, queryset=None):
        return get_object_or_404(
            self.get_queryset(),
            order_number=self.kwargs['order_number']
        )

    def _build_status_history(self, order):
        history = []

        history.append(
            {
                'title': 'Pesanan Dibuat',
                'description': 'Pesanan berhasil dibuat dan menunggu konfirmasi pembayaran.',
                'time': order.created_at,
                'is_done': True,
            }
        )

        if order.payment_status == 'paid' or order.status in ['confirmed', 'processing', 'shipped', 'delivered', 'refunded']:
            history.append(
                {
                    'title': 'Pesanan Dikonfirmasi',
                    'description': 'Pembayaran telah dikonfirmasi dan pesanan siap diproses.',
                    'time': order.paid_at or order.updated_at,
                    'is_done': True,
                }
            )

        if order.status in ['processing', 'shipped', 'delivered', 'refunded']:
            history.append(
                {
                    'title': 'Pesanan Diproses',
                    'description': 'Pesanan sedang disiapkan oleh penjual.',
                    'time': order.updated_at,
                    'is_done': True,
                }
            )

        if order.status in ['shipped', 'delivered', 'refunded']:
            history.append(
                {
                    'title': 'Pesanan Dikirim',
                    'description': 'Pesanan sudah dikirim ke alamat tujuan.',
                    'time': order.shipped_at or order.updated_at,
                    'is_done': True,
                }
            )

        if order.status in ['delivered', 'refunded']:
            history.append(
                {
                    'title': 'Pesanan Selesai',
                    'description': 'Pesanan telah diterima dengan baik.',
                    'time': order.delivered_at or order.updated_at,
                    'is_done': True,
                }
            )
        elif order.status == 'cancelled':
            history.append(
                {
                    'title': 'Pesanan Dibatalkan',
                    'description': 'Pesanan dibatalkan dan tidak dilanjutkan.',
                    'time': order.updated_at,
                    'is_done': False,
                }
            )

        return history

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        order = context['order']
        context['status_history'] = self._build_status_history(order)
        return context

    def get_template_names(self):
        return [get_template_for_device(
            self.request,
            mobile_template='storefront/mobile/pesanan-detail-mobile.html',
            desktop_template='storefront/order/detail-pesanan.html'
        )]
