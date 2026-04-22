from django.db.models import Count
from django.views.generic import TemplateView

from panel_admin.models import Banner, Category, Product, Store
from .utils import build_shop_location_from_seller


class HomeView(TemplateView):
    template_name = 'storefront/home.html'
    best_seller_limit = 12
    partner_store_limit = 18
    fallback_logo_variant_count = 8

    @staticmethod
    def _attach_shop_district(products):
        product_list = list(products)
        for product in product_list:
            shop_location = build_shop_location_from_seller(product.seller)
            product.shop_district = (
                str(shop_location).split(',')[0].strip() if shop_location else 'Sleman'
            )
            product.review_rating = product.rating or 0
        return product_list

    @staticmethod
    def _build_initials(value):
        words = [
            token
            for token in str(value or '').replace('-', ' ').replace('_', ' ').split()
            if token
        ]
        if len(words) >= 2:
            return (words[0][0] + words[-1][0]).upper()
        if words:
            return words[0][:2].upper()
        return 'TS'

    @staticmethod
    def _normalize_owner_name(seller):
        if not seller:
            return 'Seller Mitra'

        full_name = ' '.join(
            part for part in [seller.first_name, seller.last_name] if str(part).strip()
        ).strip()
        if full_name:
            return full_name

        local_part = str(getattr(seller, 'email', '') or '').split('@')[0]
        local_part = local_part.replace('.', ' ').replace('_', ' ').replace('-', ' ').strip()
        if not local_part:
            return 'Seller Mitra'

        return ' '.join(piece.capitalize() for piece in local_part.split())

    @staticmethod
    def _ensure_min_items(items, minimum):
        if not items:
            return []
        if len(items) >= minimum:
            return items
        repeat = (minimum + len(items) - 1) // len(items)
        return (items * repeat)[:minimum]

    def _get_partner_stores(self):
        stores = list(
            Store.objects.select_related('seller')
            .order_by('-updated_at', '-created_at', 'name')[:self.partner_store_limit]
        )

        partner_stores = []
        for index, store in enumerate(stores):
            seller = getattr(store, 'seller', None)
            logo_url = ''
            avatar = getattr(seller, 'avatar', None) if seller else None
            if avatar:
                try:
                    logo_url = avatar.url
                except Exception:
                    logo_url = ''

            store_name = (store.name or '').strip() or f'Toko Mitra {index + 1}'
            owner_name = self._normalize_owner_name(seller)

            partner_stores.append(
                {
                    'store_name': store_name,
                    'owner_name': owner_name,
                    'logo_url': logo_url,
                    'fallback_initials': self._build_initials(store_name),
                    'fallback_variant': (index % self.fallback_logo_variant_count) + 1,
                }
            )

        return partner_stores

    def _split_partner_rows(self, partner_stores):
        if not partner_stores:
            return [], []

        half = (len(partner_stores) + 1) // 2
        top_row = partner_stores[:half]
        bottom_row = partner_stores[half:] or list(top_row)

        return (
            self._ensure_min_items(top_row, 6),
            self._ensure_min_items(bottom_row, 6),
        )
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        active_products = Product.objects.filter(status='active').select_related(
            'category', 'seller'
        ).prefetch_related(
            'images',
            'product_reviews',
            'seller__addresses',
            'variations',
        )
        
        # Featured products
        context['featured_products'] = active_products.filter(
            is_featured=True, 
        )[:8]
        
        # New arrivals
        context['new_arrivals'] = active_products[:8]
        
        # Best sellers
        sold_products = active_products.filter(sales_count__gt=0).order_by(
            '-sales_count', '-is_featured', '-created_at'
        )
        if sold_products.exists():
            context['best_seller_section_title'] = 'Terlaris'
            context['best_sellers'] = self._attach_shop_district(
                sold_products[:self.best_seller_limit]
            )
        else:
            context['best_seller_section_title'] = 'Produk Pilihan'
            context['best_sellers'] = self._attach_shop_district(
                active_products.order_by('-is_featured', '-created_at')[:self.best_seller_limit]
            )
        
        # Categories with product count
        context['categories'] = Category.objects.filter(
            is_active=True
        ).annotate(
            product_count=Count('products')
        ).order_by('order')[:6]

        # Hero banners for homepage slider
        context['hero_banners'] = Banner.objects.filter(
            is_active=True
        ).order_by('order', '-created_at')[:6]
        
        # Special offers (products with discount)
        context['special_offers'] = active_products.filter(
            is_featured=True,
        )[:4]

        partner_stores = self._get_partner_stores()
        partner_top, partner_bottom = self._split_partner_rows(partner_stores)
        context['partner_stores_top'] = partner_top
        context['partner_stores_bottom'] = partner_bottom
        context['partner_stores_total'] = len(partner_stores)
        
        return context
