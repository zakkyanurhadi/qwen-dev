from collections import Counter
from django.db.models import Min, Prefetch
from django.shortcuts import get_object_or_404
from django.http import Http404
from django.urls import reverse
from django.views.generic import DetailView, TemplateView
from panel_admin.models import Product, ProductReview
from .utils import build_shop_location_from_seller, format_rupiah

class ProductDetailView(DetailView):
# ... (removed for brevity, but I should keep it)
    model = Product
    template_name = 'storefront/product/detail.html'
    context_object_name = 'product'
    slug_url_kwarg = 'slug'
    
    def get_queryset(self):
        return Product.objects.select_related('category', 'seller').prefetch_related(
            'seller__addresses',
            'images',
            'variations',
            Prefetch(
                'product_reviews',
                queryset=ProductReview.objects.select_related('transaction__buyer').prefetch_related('images'),
            ),
        )
    
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        # Increment view count
        obj.views_count += 1
        obj.save(update_fields=['views_count'])
        return obj
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.object
        
        reviews = list(product.product_reviews.all())
        review_count = len(reviews)
        avg_rating = (
            sum(r.rating for r in reviews) / review_count
            if review_count else 0
        )

        context['reviews'] = reviews[:10]
        context['review_count'] = review_count
        context['avg_rating'] = avg_rating
        context['display_review_count'] = review_count
        context['display_rating'] = round(avg_rating, 1) if review_count else (product.rating or 0)
        context['rating_stats'] = dict(Counter(r.rating for r in reviews))
        context['shop_location'] = build_shop_location_from_seller(product.seller)
        seller_store = getattr(product.seller, 'store', None)
        context['store_url'] = (
            reverse('landing_app:store_detail', kwargs={'store_id': seller_store.id})
            if seller_store
            else ''
        )
        
        # Related products
        context['related_products'] = Product.objects.filter(
            category=product.category,
            status='active'
        ).exclude(id=product.id).select_related('category', 'seller').prefetch_related('images')[:4]
        
        # Seller's other products
        context['seller_products'] = Product.objects.filter(
            seller=product.seller,
            status='active'
        ).exclude(id=product.id).select_related('category', 'seller').prefetch_related('images')[:4]
        
        # Wishlist is temporarily removed.
        context['in_wishlist'] = False

        # Calculate display price
        lowest_optional_price = product.variations.exclude(price__isnull=True).aggregate(
            min_price=Min('price')
        )['min_price']
        context['lowest_optional_price'] = lowest_optional_price
        
        # Set display_price (used in template) and display_price_from (for variations)
        if lowest_optional_price is not None:
            context['display_price_from'] = int(product.final_price) + int(lowest_optional_price)
            context['display_price'] = f"Rp {int(product.final_price):,}".replace(',', '.')
        else:
            context['display_price_from'] = product.final_price
            context['display_price'] = f"Rp {int(product.final_price):,}".replace(',', '.')
        
        return context

class FrontendProductDetailView(TemplateView):
    """MEMBERIKAN NILAI RANDOM UNTUK SLUG KALO DUPLIKAT"""
    # Updated template path: produk.html -> product/detail.html (konsolidasi template)
    template_name = "storefront/product/detail.html"

    def get_product(self):
        queryset = Product.objects.filter(status="active").select_related(
            "category", "seller"
        ).prefetch_related(
            "seller__addresses",
            "images",
            "variations",
            Prefetch(
                "product_reviews",
                queryset=ProductReview.objects.select_related("transaction__buyer").prefetch_related("images"),
            ),
        )

        product_id = self.request.GET.get("id")
        slug = self.request.GET.get("slug")

        if product_id:
            return get_object_or_404(queryset, pk=product_id)
        if slug:
            return get_object_or_404(queryset, slug=slug)

        product = queryset.order_by("-is_featured", "-created_at").first()
        if not product:
            raise Http404("Produk tidak ditemukan.")
        return product

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.get_product()
        reviews = list(product.product_reviews.all()) if product else []
        display_rating = product.rating if product else 0

        context.update(
            {
                "product": product,
                "reviews": reviews,
                "display_rating": display_rating,
                "display_review_count": len(reviews),
                "display_price": format_rupiah(product.final_price if product else 0),
                "shop_location": build_shop_location_from_seller(product.seller if product else None),
                "store_url": (
                    reverse("landing_app:store_detail", kwargs={"store_id": product.seller.store.id})
                    if product and getattr(product.seller, "store", None)
                    else ""
                ),
            }
        )
        return context
