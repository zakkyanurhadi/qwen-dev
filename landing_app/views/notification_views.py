from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.views.generic import TemplateView

from panel_admin.models import Notification
from panel_admin.services.notification_service import NotificationService


class NotificationListView(LoginRequiredMixin, TemplateView):
    template_name = "storefront/notif.html"
    login_url = "/auth/login/"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        notifications = Notification.objects.filter(user=self.request.user).order_by("-created_at")
        context["notifications"] = notifications
        context["unread_count"] = notifications.filter(is_read=False).count()
        return context

    def post(self, request, *args, **kwargs):
        NotificationService.mark_all_as_read(request.user)
        return redirect("landing_app:notifications")


__all__ = ["NotificationListView"]