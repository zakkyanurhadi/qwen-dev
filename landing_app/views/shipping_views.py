"""
Shipping API Views
Provides AJAX endpoints for RajaOngkir integration:
  - /api/shipping/search-destination/  (GET)
  - /api/shipping/calculate-cost/      (POST)
"""

import json

from django.http import JsonResponse
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin

from panel_admin.services.rajaongkir_service import RajaOngkirService


def _extract_services(payload, default_courier=''):
    """Normalize RajaOngkir responses into a flat service list for frontend."""
    rows = []
    if isinstance(payload, dict):
        if isinstance(payload.get('data'), list):
            rows = payload.get('data', [])
        elif isinstance(payload.get('rajaongkir', {}).get('results'), list):
            rows = payload['rajaongkir']['results']
    elif isinstance(payload, list):
        rows = payload

    services = []
    default_courier = (default_courier or '').upper()

    for row in rows:
        if not isinstance(row, dict):
            continue

        # Format with costs list: {name/code, costs:[{service,description,cost:[{value,etd}]}]}
        if isinstance(row.get('costs'), list):
            courier_name = row.get('name') or row.get('code') or default_courier
            for svc in row['costs']:
                if not isinstance(svc, dict):
                    continue

                entries = svc.get('cost')
                if isinstance(entries, dict):
                    entries = [entries]
                if not isinstance(entries, list):
                    entries = [svc]

                for entry in entries:
                    if not isinstance(entry, dict):
                        continue
                    value = entry.get('value', svc.get('value'))
                    try:
                        value = int(float(value or 0))
                    except (TypeError, ValueError):
                        value = 0
                    if value <= 0:
                        continue

                    services.append({
                        'courier_name': courier_name,
                        'service': svc.get('service') or svc.get('code') or '-',
                        'description': svc.get('description') or svc.get('name') or '-',
                        'cost': value,
                        'etd': entry.get('etd') or svc.get('etd') or '-',
                    })
            continue

        # Flatten format: each row already a service entry
        raw_cost = row.get('cost')
        if isinstance(raw_cost, list) and raw_cost:
            raw_cost = raw_cost[0]
        if isinstance(raw_cost, dict):
            value = raw_cost.get('value')
            etd = raw_cost.get('etd') or row.get('etd') or '-'
        else:
            value = row.get('value', row.get('price', raw_cost))
            etd = row.get('etd') or '-'

        try:
            value = int(float(value or 0))
        except (TypeError, ValueError):
            value = 0
        if value <= 0:
            continue

        services.append({
            'courier_name': row.get('courier_name') or row.get('name') or row.get('code') or default_courier,
            'service': row.get('service') or row.get('code') or '-',
            'description': row.get('description') or row.get('name') or '-',
            'cost': value,
            'etd': etd,
        })

    return services


class SearchDestinationView(LoginRequiredMixin, View):
    """Search domestic destinations for origin/destination autocomplete."""

    def get(self, request, *args, **kwargs):
        keyword = request.GET.get('search', '').strip()
        if not keyword or len(keyword) < 2:
            return JsonResponse({'success': False, 'error': 'Masukkan minimal 2 karakter.'}, status=400)

        result = RajaOngkirService.search_destination(keyword, limit=15)
        if result['success']:
            return JsonResponse(result)
        return JsonResponse(result, status=result.get('status', 502))


class CalculateCostView(LoginRequiredMixin, View):
    """Calculate domestic shipping cost via RajaOngkir."""

    def post(self, request, *args, **kwargs):
        # Accept both form-encoded and JSON body
        if request.content_type and 'json' in request.content_type:
            try:
                body = json.loads(request.body)
            except json.JSONDecodeError:
                return JsonResponse({'success': False, 'error': 'Invalid JSON.'}, status=400)
        else:
            body = request.POST

        origin = body.get('origin', '').strip() if isinstance(body.get('origin'), str) else body.get('origin')
        destination = body.get('destination', '').strip() if isinstance(body.get('destination'), str) else body.get('destination')
        weight = body.get('weight', 0)
        courier = body.get('courier', '').strip() if isinstance(body.get('courier'), str) else body.get('courier', '')

        # Validation
        errors = []
        if not origin:
            errors.append('Origin wajib diisi.')
        if not destination:
            errors.append('Destination wajib diisi.')
        try:
            weight = int(weight)
            if weight <= 0:
                errors.append('Berat harus lebih dari 0 gram.')
        except (ValueError, TypeError):
            errors.append('Berat harus berupa angka.')
        if not courier:
            errors.append('Kurir wajib dipilih.')

        if errors:
            return JsonResponse({'success': False, 'error': ' '.join(errors)}, status=400)

        result = RajaOngkirService.calculate_cost(origin, destination, weight, courier)
        if result['success']:
            raw = result.get('data')
            services = _extract_services(raw, courier)
            return JsonResponse({
                'success': True,
                'data': raw,
                'services': services,
            })
        return JsonResponse(result, status=502)
