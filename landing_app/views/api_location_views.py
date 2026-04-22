import requests
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.views.generic import View
from .utils import (
    get_emsifa_api_base_url,
    get_nominatim_api_base_url,
    get_rajaongkir_api_key,
    get_rajaongkir_base_url
)


class RajaOngkirProvinceView(LoginRequiredMixin, View):
    """API endpoint untuk mendapatkan list provinsi (Emsifa API)"""
    def get(self, request, *args, **kwargs):
        try:
            response = requests.get(
                f"{get_emsifa_api_base_url()}/provinces.json",
                timeout=5
            )
            if response.status_code == 200:
                provinces = response.json()
                return JsonResponse({"success": True, "data": provinces})
            else:
                return JsonResponse({"success": False, "error": "Failed to fetch provinces"}, status=500)
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)


class RajaOngkirCityView(LoginRequiredMixin, View):
    """API endpoint untuk mendapatkan list kota/kabupaten (Emsifa API)"""
    def get(self, request, *args, **kwargs):
        province_id = request.GET.get("province_id")
        if not province_id:
            return JsonResponse({"success": False, "error": "province_id required"}, status=400)
        
        try:
            response = requests.get(
                f"{get_emsifa_api_base_url()}/regencies/{province_id}.json",
                timeout=5
            )
            if response.status_code == 200:
                cities = response.json()
                return JsonResponse({"success": True, "data": cities})
            else:
                return JsonResponse({"success": False, "error": "Failed to fetch cities"}, status=500)
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)


class EmsifaDistrictView(LoginRequiredMixin, View):
    """API endpoint untuk mendapatkan list kecamatan (districts) (EMSIFA API)"""
    def get(self, request, *args, **kwargs):
        city_id = request.GET.get("city_id")
        if not city_id:
            return JsonResponse({"success": False, "error": "city_id required"}, status=400)
        
        try:
            response = requests.get(
                f"{get_emsifa_api_base_url()}/districts/{city_id}.json",
                timeout=5
            )
            if response.status_code == 200:
                districts = response.json()
                return JsonResponse({"success": True, "data": districts})
            else:
                return JsonResponse({"success": False, "error": "Failed to fetch districts"}, status=500)
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)


class EmsifaVillageView(LoginRequiredMixin, View):
    """API endpoint untuk mendapatkan list kelurahan (villages) dengan kode pos (Emsifa + RajaOngkir)"""
    def get(self, request, *args, **kwargs):
        district_id = request.GET.get("district_id")
        district_name = request.GET.get("district_name", "")
        
        if not district_id:
            return JsonResponse({"success": False, "error": "district_id required"}, status=400)
        
        try:
            # 1. Fetch official villages list from Emsifa
            response = requests.get(
                f"{get_emsifa_api_base_url()}/villages/{district_id}.json",
                timeout=5
            )
            if response.status_code != 200:
                return JsonResponse({"success": False, "error": "Failed to fetch villages from Emsifa"}, status=500)
            
            villages = response.json()
            
            # 2. Try to get postcodes from RajaOngkir (Komerce) if district_name is provided
            postcode_map = {}
            if district_name:
                from panel_admin.services.rajaongkir_service import RajaOngkirService
                # Search RajaOngkir Komerce for this district name
                ro_result = RajaOngkirService.search_destination(district_name, limit=50)
                if ro_result.get('success'):
                    ro_data = ro_result.get('data', {}).get('data', [])
                    for item in ro_data:
                        v_name_ro = (item.get('subdistrict_name') or '').upper().strip()
                        pc = item.get('zip_code') or ''
                        if v_name_ro and pc:
                            if v_name_ro not in postcode_map:
                                postcode_map[v_name_ro] = []
                            if pc not in postcode_map[v_name_ro]:
                                postcode_map[v_name_ro].append(pc)

            # 3. Enrich Emsifa villages with postcodes
            for v in villages:
                v_name_emsifa = (v.get('name') or v.get('nama', '')).upper().strip()
                postcodes = postcode_map.get(v_name_emsifa, [])
                
                if not postcodes:
                    clean_name = v_name_emsifa.replace('DESA ', '').replace('KELURAHAN ', '').strip()
                    postcodes = postcode_map.get(clean_name, [])
                
                if not postcodes:
                    for ro_name, ro_pcs in postcode_map.items():
                        if v_name_emsifa in ro_name or ro_name in v_name_emsifa:
                            postcodes = ro_pcs
                            break

                v['postcodes'] = postcodes
                
            return JsonResponse({"success": True, "data": villages})
            
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)


class NominatimGeocodeView(LoginRequiredMixin, View):
    """API endpoint untuk geocoding alamat menggunakan Nominatim OpenStreetMap"""
    def get(self, request, *args, **kwargs):
        address = request.GET.get("address", "")
        city = request.GET.get("city", "")
        province = request.GET.get("province", "")
        
        if not address:
            return JsonResponse({"success": False, "error": "address required"}, status=400)
        
        query_parts = [address]
        if city:
            query_parts.append(city)
        if province:
            query_parts.append(province)
        query_parts.append("Indonesia")
        
        query = ", ".join(query_parts)
        
        try:
            response = requests.get(
                f"{get_nominatim_api_base_url()}/search",
                params={
                    "q": query,
                    "format": "json",
                    "limit": 5,
                    "countrycodes": "id"
                },
                headers={
                    "User-Agent": "KopmassShop/1.0"
                },
                timeout=5
            )
            if response.status_code == 200:
                results = response.json()
                return JsonResponse({"success": True, "data": results})
            else:
                return JsonResponse({"success": False, "error": "Failed to geocode address"}, status=500)
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)


class RajaOngkirShippingCostView(LoginRequiredMixin, View):
    """API endpoint untuk menghitung ongkos kirim menggunakan RajaOngkir"""
    def post(self, request, *args, **kwargs):
        origin = request.POST.get("origin")
        destination = request.POST.get("destination")
        weight = request.POST.get("weight", "1000")
        courier = request.POST.get("courier", "jne")
        
        if not origin or not destination:
            return JsonResponse({"success": False, "error": "origin and destination required"}, status=400)
        
        api_key = get_rajaongkir_api_key()
        if not api_key:
            return JsonResponse({"success": False, "error": "API key not configured"}, status=500)
        
        try:
            response = requests.post(
                f"{get_rajaongkir_base_url()}/cost",
                data={
                    "origin": origin,
                    "destination": destination,
                    "weight": weight,
                    "courier": courier
                },
                headers={"key": api_key},
                timeout=10
            )
            if response.status_code == 200:
                data = response.json()
                costs = data.get("rajaongkir", {}).get("results", [])
                
                courier_options = []
                for result in costs:
                    for cost in result.get("costs", []):
                        courier_options.append({
                            "service": cost.get("service", ""),
                            "description": cost.get("description", ""),
                            "cost": cost.get("cost", {}).get("value", 0),
                            "etd": cost.get("cost", {}).get("etd", ""),
                            "note": cost.get("note", "")
                        })
                
                return JsonResponse({"success": True, "data": courier_options})
            else:
                return JsonResponse({"success": False, "error": "Failed to calculate shipping cost"}, status=500)
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)
