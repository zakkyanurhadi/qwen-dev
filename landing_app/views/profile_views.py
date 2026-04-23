from django.views.generic import View
from django.shortcuts import render, redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from panel_admin.models import Notification, Store, User

from .mobile_utils import get_template_for_device


class ProfileView(LoginRequiredMixin, View):
    login_url = '/auth/login/'

    def get(self, request, *args, **kwargs):
        template_name = get_template_for_device(
            request,
            mobile_template='storefront/mobile/profile-mobile.html',
            desktop_template='storefront/auth/profile.html'
        )

        # Get unread notifications count
        unread_notifications = 0
        if request.user.is_authenticated:
            unread_notifications = Notification.objects.filter(
                user=request.user,
                is_read=False
            ).count()

        context = {
            'user': request.user,
            'unread_notifications': unread_notifications,
        }

        return render(request, template_name, context)
    
    def post(self, request, *args, **kwargs):
        user = request.user

        # Update basic info
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.phone = request.POST.get('phone', '')

        # Update avatar if provided
        if 'avatar' in request.FILES:
            user.avatar = request.FILES['avatar']

        # Update seller info
        if user.is_seller_user:
            store, _ = Store.objects.get_or_create(
                seller=user,
                defaults={'name': request.POST.get('store_name', '').strip() or user.email},
            )
            store.name = request.POST.get('store_name', '').strip()
            store.description = request.POST.get('store_description', '')
            store.save()

        # Change password
        current_password = request.POST.get('current_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if current_password and new_password:
            if user.check_password(current_password):
                if new_password == confirm_password:
                    if len(new_password) >= 8:
                        user.set_password(new_password)
                        messages.success(request, 'Password berhasil diubah. Silakan login kembali.')
                    else:
                        messages.error(request, 'Password baru minimal 8 karakter.')
                        template_name = get_template_for_device(request, 'storefront/mobile/profile-mobile.html', 'storefront/auth/profile.html')
                        return render(request, template_name)
                else:
                    messages.error(request, 'Password baru tidak cocok.')
                    template_name = get_template_for_device(request, 'storefront/mobile/profile-mobile.html', 'storefront/auth/profile.html')
                    return render(request, template_name)
            else:
                messages.error(request, 'Password saat ini salah.')
                template_name = get_template_for_device(request, 'storefront/mobile/profile-mobile.html', 'storefront/auth/profile.html')
                return render(request, template_name)

        user.save()
        messages.success(request, 'Profil berhasil diperbarui.')
        return redirect('landing_app:profile')


class EditProfileView(LoginRequiredMixin, View):
    login_url = '/auth/login/'

    def get(self, request, *args, **kwargs):
        template_name = get_template_for_device(
            request,
            mobile_template='storefront/mobile/edit-profile-mobile.html',
            desktop_template='storefront/auth/profile.html'
        )
        context = {'user': request.user}
        return render(request, template_name, context)

    def post(self, request, *args, **kwargs):
        user = request.user

        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.phone = request.POST.get('phone', '')

        if 'avatar' in request.FILES:
            user.avatar = request.FILES['avatar']

        if user.is_seller_user:
            store, _ = Store.objects.get_or_create(
                seller=user,
                defaults={'name': request.POST.get('store_name', '').strip() or user.email},
            )
            store.name = request.POST.get('store_name', '').strip()
            store.description = request.POST.get('store_description', '')
            store.save()

        current_password = request.POST.get('current_password')
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if current_password and new_password:
            if user.check_password(current_password):
                if new_password == confirm_password:
                    if len(new_password) >= 8:
                        user.set_password(new_password)
                        messages.success(request, 'Password berhasil diubah. Silakan login kembali.')
                    else:
                        messages.error(request, 'Password baru minimal 8 karakter.')
                        template_name = get_template_for_device(request, 'storefront/mobile/edit-profile-mobile.html', 'storefront/auth/profile.html')
                        return render(request, template_name)
                else:
                    messages.error(request, 'Password baru tidak cocok.')
                    template_name = get_template_for_device(request, 'storefront/mobile/edit-profile-mobile.html', 'storefront/auth/profile.html')
                    return render(request, template_name)
            else:
                messages.error(request, 'Password saat ini salah.')
                template_name = get_template_for_device(request, 'storefront/mobile/edit-profile-mobile.html', 'storefront/auth/profile.html')
                return render(request, template_name)

        user.save()
        messages.success(request, 'Profil berhasil diperbarui.')
        return redirect('landing_app:profile')
