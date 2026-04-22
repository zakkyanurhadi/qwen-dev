from django.db.models import Avg, Q
from django.utils.text import slugify
from django.views.generic import ListView

from panel_admin.models import Product, Category


class SearchView(ListView):
    template_name = 'storefront/product/search.html'
    context_object_name = 'products'
    paginate_by = 12

    def _get_keyword(self):
        return self.request.GET.get('keyword', self.request.GET.get('q', '')).strip()

    def _get_category_slug(self):
        category_slug = (
            self.kwargs.get('slug')
            or self.request.GET.get('category')
            or self.request.GET.get('slug')
            or ''
        ).strip()

        category_name = self.request.GET.get('category_name', '').strip()
        if not category_slug and category_name:
            normalized_slug = slugify(category_name)
            category_slug = (
                Category.objects.filter(
                    Q(slug=normalized_slug) | Q(name__iexact=category_name),
                    is_active=True,
                )
                .values_list('slug', flat=True)
                .first()
                or normalized_slug
            )

        return category_slug
    
    def get_queryset(self):
        keyword = self._get_keyword()
        self.keyword = keyword
        category_slug = self._get_category_slug()
        self.current_category_slug = category_slug

        queryset = Product.objects.filter(status='active').select_related(
            'category', 'seller', 'seller__store'
        ).prefetch_related('images', 'product_reviews')

        if keyword:
            queryset = queryset.filter(
                Q(name__icontains=keyword)
                | Q(description__icontains=keyword)
                | Q(category__name__icontains=keyword)
                | Q(seller__store__name__icontains=keyword)
            )

        # Filter by category
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)

        # Filter by price
        min_price = self.request.GET.get('min_price', '').strip()
        max_price = self.request.GET.get('max_price', '').strip()
        if min_price:
            queryset = queryset.filter(price__gte=min_price)
        if max_price:
            queryset = queryset.filter(price__lte=max_price)

        # Sorting
        sort = self.request.GET.get('sort', 'relevance')
        if sort in {'price_low', 'harga_asc'}:
            queryset = queryset.order_by('price')
        elif sort in {'price_high', 'harga_desc'}:
            queryset = queryset.order_by('-price')
        elif sort == 'popular':
            queryset = queryset.order_by('-sales_count')
        elif sort in {'rating', 'rating_desc'}:
            queryset = queryset.annotate(avg_rating=Avg('product_reviews__rating')).order_by('-avg_rating')
        elif sort in {'newest', 'terbaru'}:
            queryset = queryset.order_by('-created_at')
        elif sort in {'name_asc', 'nama_asc'}:
            queryset = queryset.order_by('name')
        else:
            queryset = queryset.order_by('-sales_count', '-created_at')
        
        return queryset.distinct()
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['keyword'] = self.keyword
        context['query'] = self.keyword
        context['search_query'] = self.keyword
        context['total_results'] = context['paginator'].count if context.get('paginator') else 0
        context['categories'] = Category.objects.filter(is_active=True).order_by('order', 'name')
        context['current_category'] = self.current_category_slug
        context['current_sort'] = self.request.GET.get('sort', 'relevance')
        context['min_price'] = self.request.GET.get('min_price', '')
        context['max_price'] = self.request.GET.get('max_price', '')
        return context
