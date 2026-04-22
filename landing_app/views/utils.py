from __future__ import annotations

import uuid

import requests
from django.conf import settings
from django.shortcuts import get_object_or_404
from panel_admin.models import Order


def get_rajaongkir_api_key():
    """Get RajaOngkir API key from settings"""
    return getattr(settings, 'RAJAONGKIR_API_KEY', '')


def get_rajaongkir_base_url():
    """Get RajaOngkir base URL from settings"""
    return getattr(settings, 'RAJAONGKIR_BASE_URL', 'https://api.rajaongkir.com/starter')


def get_emsifa_api_base_url():
    """Get EMSIFA API base URL from settings"""
    return getattr(settings, 'EMSIFA_API_BASE_URL', 'https://emsifa.github.io/api-wilayah-indonesia/api')


def get_nominatim_api_base_url():
    """Get Nominatim API base URL from settings"""
    return getattr(settings, 'NOMINATIM_API_BASE_URL', 'https://nominatim.openstreetmap.org')


def build_turnstile_context():
    site_key = str(getattr(settings, 'TURNSTILE_SITE_KEY', '') or '').strip()
    enabled = bool(getattr(settings, 'TURNSTILE_ENABLED', False) and site_key)
    return {
        'turnstile_enabled': enabled,
        'turnstile_site_key': site_key,
    }


def verify_turnstile_response(request):
    context = build_turnstile_context()
    if not context['turnstile_enabled']:
        return True, ''

    secret_key = str(getattr(settings, 'TURNSTILE_SECRET_KEY', '') or '').strip()
    if not secret_key:
        return False, 'Konfigurasi verifikasi keamanan belum lengkap. Hubungi admin.'

    token = (request.POST.get('cf-turnstile-response') or '').strip()
    if not token:
        return False, 'Silakan selesaikan verifikasi keamanan terlebih dahulu.'

    verify_url = str(
        getattr(settings, 'TURNSTILE_VERIFY_URL', 'https://challenges.cloudflare.com/turnstile/v0/siteverify')
        or 'https://challenges.cloudflare.com/turnstile/v0/siteverify'
    ).strip()
    timeout_seconds = int(getattr(settings, 'TURNSTILE_TIMEOUT_SECONDS', 5) or 5)

    forwarded_for = str(request.META.get('HTTP_X_FORWARDED_FOR', '') or '').split(',')[0].strip()
    remote_ip = forwarded_for or str(request.META.get('REMOTE_ADDR', '') or '').strip()

    payload = {
        'secret': secret_key,
        'response': token,
        'idempotency_key': str(uuid.uuid4()),
    }
    if remote_ip:
        payload['remoteip'] = remote_ip

    try:
        response = requests.post(
            verify_url,
            data=payload,
            timeout=timeout_seconds,
        )
        try:
            result = response.json()
        except ValueError:
            result = {}
    except requests.RequestException:
        return False, 'Layanan verifikasi keamanan sedang bermasalah. Coba lagi sebentar.'

    if result.get('success') is True:
        return True, ''

    error_codes = result.get('error-codes') or []
    if 'timeout-or-duplicate' in error_codes:
        return False, 'Verifikasi keamanan kedaluwarsa. Silakan coba lagi.'
    if 'missing-input-response' in error_codes or 'invalid-input-response' in error_codes:
        return False, 'Verifikasi keamanan tidak valid. Silakan ulangi.'
    if 'missing-input-secret' in error_codes or 'invalid-input-secret' in error_codes:
        return False, 'Konfigurasi verifikasi keamanan tidak valid. Hubungi admin.'

    return False, 'Verifikasi keamanan gagal. Silakan coba lagi.'


def format_rupiah(value):
    amount = int(value or 0)
    return f"Rp {amount:,}".replace(",", ".")


def build_shop_location_from_seller(seller, default_location="Sleman"):
    """Build display location from seller address (kecamatan + kota)."""
    if not seller:
        return default_location

    addresses_manager = getattr(seller, "addresses", None)
    if addresses_manager is None:
        return default_location

    addresses = list(addresses_manager.all())
    if not addresses:
        return default_location

    primary_address = next((address for address in addresses if address.is_default), addresses[0])
    district = (primary_address.sub_district or "").strip()
    city = (primary_address.city or "").strip()

    if district and city:
        return f"{district}, {city}"
    if district:
        return district
    if city:
        return city
    return default_location


def resolve_buyer_order(user, order_ref):
    queryset = (
        Order.objects.filter(buyer=user)
        .select_related("seller", "payment")
        .prefetch_related("items", "items__product", "items__product__images")
    )

    if str(order_ref).isdigit():
        order = queryset.filter(pk=int(order_ref)).first()
        if order:
            return order

    return get_object_or_404(queryset, order_number=order_ref)
