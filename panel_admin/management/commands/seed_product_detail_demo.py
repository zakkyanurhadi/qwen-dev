from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from panel_admin.models import Category, Product, ProductImage, Store, User


DEFAULT_CATEGORY = {
    "slug": "jasa",
    "name": "Jasa",
    "icon_key": "service",
}

DEFAULT_PRODUCT = {
    "name": "Jasa Desain Logo UMKM Paket Basic",
    "slug": "jasa-01-jasa-desain-logo-umkm-paket-basic",
    "description": (
        "Paket desain logo untuk UMKM dengan 2 konsep awal, revisi minor, "
        "dan file final siap pakai untuk kebutuhan branding toko."
    ),
    "price": 125000,
}

DEFAULT_IMAGE_PATHS = (
    "static/store/album/desain.jpg",
    "static/store/album/produk.jpg",
    "static/store/album/produk1.png",
    "static/store/album/tas_bambu.jpg",
)


class Command(BaseCommand):
    help = "Seed 1 produk demo detail page dengan tepat 4 gambar untuk pengujian galeri/zoom."

    def add_arguments(self, parser):
        parser.add_argument(
            "--seller-email",
            type=str,
            default="",
            help="Email seller pemilik produk demo. Jika kosong, pakai seller pertama yang tersedia.",
        )
        parser.add_argument(
            "--slug",
            type=str,
            default=DEFAULT_PRODUCT["slug"],
            help="Slug produk demo. Default mengikuti slug standar halaman detail.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        seller = self._resolve_seller(str(options.get("seller_email") or "").strip().lower())
        self._ensure_store(seller)

        category, _ = Category.objects.update_or_create(
            slug=DEFAULT_CATEGORY["slug"],
            defaults={
                "name": DEFAULT_CATEGORY["name"],
                "icon_key": DEFAULT_CATEGORY["icon_key"],
                "is_active": True,
            },
        )

        slug = str(options.get("slug") or DEFAULT_PRODUCT["slug"]).strip()
        if not slug:
            raise CommandError("Slug produk demo tidak boleh kosong.")

        product, created = Product.objects.update_or_create(
            slug=slug,
            defaults={
                "seller": seller,
                "category": category,
                "name": DEFAULT_PRODUCT["name"],
                "description": DEFAULT_PRODUCT["description"],
                "price": DEFAULT_PRODUCT["price"],
                "weight": 0,
                "status": "active",
                "is_featured": True,
                "views_count": 0,
                "sales_count": 0,
            },
        )

        attached = self._set_product_images(product, DEFAULT_IMAGE_PATHS)
        action = "created" if created else "updated"

        self.stdout.write(
            self.style.SUCCESS(
                f"Produk demo {action}: {product.slug} | gambar terpasang: {attached}"
            )
        )

    def _resolve_seller(self, seller_email: str) -> User:
        if seller_email:
            seller = User.objects.filter(email__iexact=seller_email, role_id="seller").first()
            if not seller:
                raise CommandError(f"Seller dengan email '{seller_email}' tidak ditemukan.")
            return seller

        seller = User.objects.filter(role_id="seller").order_by("created_at").first()
        if not seller:
            raise CommandError(
                "Tidak ada akun seller. Buat seller dulu atau jalankan seed_catalog untuk menyiapkan akun seller."
            )
        return seller

    def _ensure_store(self, seller: User) -> None:
        default_name = seller.email.split("@")[0]
        Store.objects.get_or_create(
            seller=seller,
            defaults={
                "name": default_name,
                "description": "Store default untuk produk demo detail.",
                "supplier_id": str(seller.id),
            },
        )

    def _set_product_images(self, product: Product, relative_paths: tuple[str, ...]) -> int:
        product.images.all().delete()

        attached = 0
        for index, relative_path in enumerate(relative_paths[:4]):
            source_path = Path(settings.BASE_DIR) / relative_path
            if not source_path.exists():
                self.stdout.write(self.style.WARNING(f"File gambar tidak ditemukan: {relative_path}"))
                continue

            with source_path.open("rb") as image_file:
                ProductImage.objects.create(
                    product=product,
                    image=File(
                        image_file,
                        name=f"seed/{slugify(product.slug)}-{index + 1}{source_path.suffix.lower()}",
                    ),
                    is_main=index == 0,
                    alt_text=f"{product.name} #{index + 1}",
                )
            attached += 1

        if attached < 4:
            self.stdout.write(
                self.style.WARNING(
                    f"Gambar terpasang baru {attached}. Pastikan 4 file sumber tersedia di static/store/album/."
                )
            )
        return attached
