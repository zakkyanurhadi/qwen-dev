from django.db.models import Avg, Q
from django.shortcuts import get_object_or_404
from django.views.generic import ListView

from panel_admin.models import Category, Product, Store

from .utils import build_shop_location_from_seller


class StoreDetailView(ListView):
    template_name = "storefront/store.html"
    context_object_name = "products"
    paginate_by = 12

    def _get_shop(self):
        if hasattr(self, "_shop"):
            return self._shop

        self._shop = get_object_or_404(
            Store.objects.select_related("seller").prefetch_related("seller__addresses"),
            id=self.kwargs["store_id"],
        )
        return self._shop

    def get_queryset(self):
        shop = self._get_shop()
        queryset = (
            Product.objects.filter(seller=shop.seller, status="active")
            .select_related("category", "seller")
            .prefetch_related("images", "product_reviews")
        )

        query = self.request.GET.get("q", "").strip()
        if not query:
            query = self.request.GET.get("keyword", "").strip()
        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(description__icontains=query)
                | Q(category__name__icontains=query)
            )

        category_slug = self.request.GET.get("category", "").strip()
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)

        min_price = self.request.GET.get("min_price", "").strip()
        max_price = self.request.GET.get("max_price", "").strip()
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        sort = self.request.GET.get("sort", "").strip()
        if sort == "price_asc":
            queryset = queryset.order_by("price", "-created_at")
        elif sort == "price_desc":
            queryset = queryset.order_by("-price", "-created_at")
        elif sort == "popular":
            queryset = queryset.order_by("-sales_count", "-created_at")
        elif sort == "rating":
            queryset = queryset.annotate(avg_rating=Avg("product_reviews__rating")).order_by(
                "-avg_rating", "-created_at"
            )
        else:
            queryset = queryset.order_by("-created_at")

        self.total_products = queryset.count()
        self.query = query
        self.current_category = category_slug
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        shop = self._get_shop()

        context["hide_header_search"] = True
        context["shop"] = shop
        context["shop_location"] = build_shop_location_from_seller(shop.seller)
        context["total_products"] = getattr(self, "total_products", 0)
        context["query"] = getattr(self, "query", "")
        context["current_category"] = getattr(self, "current_category", "")
        context["categories"] = (
            Category.objects.filter(
                is_active=True,
                products__seller=shop.seller,
                products__status="active",
            )
            .distinct()
            .order_by("name")
        )
        return context
