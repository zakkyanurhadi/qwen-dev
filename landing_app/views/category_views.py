from django.core.paginator import Paginator
from django.db.models import Avg, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.text import slugify
from django.views import View
from django.views.generic import ListView, TemplateView

from panel_admin.models import Category, Product


class CategoryView(ListView):
    template_name = 'storefront/product/category.html'
    context_object_name = 'products'
    paginate_by = 12

    def get_queryset(self):
        self.category = get_object_or_404(
            Category, slug=self.kwargs['slug'], is_active=True
        )

        queryset = Product.objects.filter(
            category=self.category,
            status='active'
        ).select_related('category', 'seller', 'seller__store').prefetch_related(
            'images', 'product_reviews'
        )

        search_query = self.request.GET.get('q', '').strip()
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query)
                | Q(description__icontains=search_query)
                | Q(category__name__icontains=search_query)
                | Q(seller__store__name__icontains=search_query)
            )

        sort_by = self.request.GET.get('sort', 'terbaru')
        if sort_by == 'harga_asc':
            queryset = queryset.order_by('price', '-created_at')
        elif sort_by == 'harga_desc':
            queryset = queryset.order_by('-price', '-created_at')
        elif sort_by == 'rating_desc':
            queryset = queryset.annotate(avg_rating=Avg('product_reviews__rating')).order_by(
                '-avg_rating', '-created_at'
            )
        elif sort_by == 'nama_asc':
            queryset = queryset.order_by('name', '-created_at')
        else:
            queryset = queryset.order_by('-created_at')

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['category'] = self.category
        context['current_category'] = self.category.name
        context['current_category_slug'] = self.category.slug
        context['current_sort'] = self.request.GET.get('sort', 'terbaru')
        context['sort_by'] = self.request.GET.get('sort', 'terbaru')
        context['search_query'] = self.request.GET.get('q', '').strip()
        context['is_all_categories'] = False
        context['total_products'] = context['page_obj'].paginator.count
        context['all_categories'] = Category.objects.filter(is_active=True).order_by('created_at')
        return context


class FrontendKategoriView(TemplateView):
    """MEMBERIKAN NILAI RANDOM UNTUK SLUG KALO DUPLIKAT"""
    template_name = "storefront/product/category.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        products = Product.objects.filter(status="active").select_related(
            "category", "seller"
        ).prefetch_related("images", "product_reviews")

        category_name = self.request.GET.get("category_name", "").strip()
        category_slug = self.kwargs.get("slug", "") or self.request.GET.get("slug", "").strip()
        search_query = self.request.GET.get("q", "").strip()
        sort_by = self.request.GET.get("sort", "terbaru")

        category_obj = None

        if category_slug:
            category_obj = get_object_or_404(Category, slug=category_slug, is_active=True)
            products = products.filter(category=category_obj)
            category_name = category_obj.name
        elif category_name:
            category_filter = Q(category__name__iexact=category_name) | Q(
                category__slug=slugify(category_name)
            )
            products = products.filter(category_filter)

        if search_query:
            products = products.filter(
                Q(name__icontains=search_query)
                | Q(description__icontains=search_query)
                | Q(category__name__icontains=search_query)
                | Q(seller__store__name__icontains=search_query)
            )

        if sort_by == "harga_asc":
            products = products.order_by("price", "-created_at")
        elif sort_by == "harga_desc":
            products = products.order_by("-price", "-created_at")
        elif sort_by == "rating_desc":
            products = products.annotate(avg_rating=Avg("product_reviews__rating")).order_by(
                "-avg_rating", "-created_at"
            )
        elif sort_by == "nama_asc":
            products = products.order_by("name")
        else:
            products = products.order_by("-created_at")

        paginator = Paginator(products, 12)
        page_obj = paginator.get_page(self.request.GET.get("page"))

        context.update(
            {
                "products": page_obj.object_list,
                "page_obj": page_obj,
                "current_category": category_name or "Semua Kategori",
                "current_category_slug": category_slug or "",
                "is_all_categories": not (category_slug or category_name),
                "current_sort": sort_by,
                "sort_by": sort_by,
                "search_query": search_query,
                "total_products": page_obj.paginator.count,
                "all_categories": Category.objects.filter(is_active=True).order_by("created_at"),
            }
        )
        return context


class CategoryApiView(View):
    """
    API JSON endpoint untuk AJAX category switching.
    GET /api/category-products/?slug=makanan&q=&sort=terbaru&page=1
    """

    def get(self, request):
        slug = request.GET.get("slug", "").strip()
        search_query = request.GET.get("q", "").strip()
        sort_by = request.GET.get("sort", "terbaru")
        page_num = request.GET.get("page", 1)

        products = Product.objects.filter(status="active").select_related(
            "category", "seller", "seller__store"
        ).prefetch_related("images", "product_reviews")

        category_name = "Semua"
        is_all = True

        if slug:
            category = get_object_or_404(Category, slug=slug, is_active=True)
            products = products.filter(category=category)
            category_name = category.name
            is_all = False

        if search_query:
            products = products.filter(
                Q(name__icontains=search_query)
                | Q(description__icontains=search_query)
                | Q(category__name__icontains=search_query)
                | Q(seller__store__name__icontains=search_query)
            )

        if sort_by == "harga_asc":
            products = products.order_by("price", "-created_at")
        elif sort_by == "harga_desc":
            products = products.order_by("-price", "-created_at")
        elif sort_by == "rating_desc":
            products = products.annotate(
                avg_rating=Avg("product_reviews__rating")
            ).order_by("-avg_rating", "-created_at")
        elif sort_by == "nama_asc":
            products = products.order_by("name")
        else:
            products = products.order_by("-created_at")

        paginator = Paginator(products, 12)
        page_obj = paginator.get_page(page_num)

        product_list = []
        for p in page_obj.object_list:
            img_url = ""
            if p.image:
                try:
                    img_url = p.image.url
                except Exception:
                    img_url = ""
            product_list.append({
                "name": p.name,
                "slug": p.slug,
                "price": f"{int(p.price):,}".replace(",", "."),
                "rating": str(p.rating),
                "image_url": img_url,
                "detail_url": reverse("landing_app:product_detail", kwargs={"slug": p.slug}),
            })

        return JsonResponse({
            "products": product_list,
            "category_name": category_name,
            "category_slug": slug,
            "is_all": is_all,
            "sort_by": sort_by,
            "query": search_query,
            "total": paginator.count,
            "page": page_obj.number,
            "num_pages": paginator.num_pages,
            "has_previous": page_obj.has_previous(),
            "has_next": page_obj.has_next(),
            "previous_page": page_obj.previous_page_number() if page_obj.has_previous() else None,
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        })
