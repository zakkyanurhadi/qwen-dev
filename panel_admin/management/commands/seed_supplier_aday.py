import urllib.request

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from panel_admin.models import Category, Product, ProductImage, ProductVariation, Store, User


SUPPLIER_DATA = {
    "id_supplier": "73234df6-14a5-499f-8c8c-6a21dc502a94",
    "nama": "AD&AY Snack",
    "no_hp": "089603905556",
    "email": "zakygamers280605@gmail.com",
}

PRODUCTS = [
    {
        "name": "Kentang Musyofa",
        "slug": "aday-kentang-musyofa",
        "description": "Kentang premium berkualitas untuk camilan atau masakan. Cocok untuk dijual kembali atau konsumsi sendiri.",
        "price": 25000,
        "weight": 200,
        "image_url": "http://koperasi-umkm.privatedomain.site/media/product_images/scaled_eeb7c757-3c47-4fb4-bdc0-a82d310c17a57794211639441961085.jpg",
        "variants": (
            {"label": "Kemasan 100gr", "price_delta": 0},
            {"label": "Kemasan 250gr", "price_delta": 12000},
            {"label": "Kemasan 500gr", "price_delta": 25000},
        ),
    },
    {
        "name": "Kering Kentang",
        "slug": "aday-kering-kentang",
        "description": "Kering kentang renyah dengan bumbu pilihan, cocok untuk lauk atau camilan.",
        "price": 30000,
        "weight": 150,
        "image_url": "http://koperasi-umkm.privatedomain.site/media/product_images/scaled_1121a815-19a1-4103-a0ad-3d30b83dcd5e5138047462932220904.jpg",
        "variants": (
            {"label": "Kemasan 100gr", "price_delta": 0},
            {"label": "Kemasan 250gr", "price_delta": 15000},
            {"label": "Kemasan 500gr", "price_delta": 30000},
        ),
    },
    {
        "name": "Peyek Kacang Tanah",
        "slug": "aday-peyek-kacang-tanah",
        "description": "Peyek kacang tanah renyah dengan cita rasa tradisional khas Yogyakarta.",
        "price": 16000,
        "weight": 100,
        "image_url": "http://koperasi-umkm.privatedomain.site/media/product_images/scaled_b76c6495-256e-40e3-8607-7268d05648e16753280932216612632.jpg",
        "variants": (
            {"label": "Kemasan 100gr", "price_delta": 0},
            {"label": "Kemasan 200gr", "price_delta": 10000},
            {"label": "Kemasan 400gr", "price_delta": 20000},
        ),
    },
    {
        "name": "Peyek Kacang Hijau",
        "slug": "aday-peyek-kacang-hijau",
        "description": "Peyek kacang hijau renyah dengan aroma dan rasa yang khas.",
        "price": 15000,
        "weight": 100,
        "image_url": "http://koperasi-umkm.privatedomain.site/media/product_images/scaled_b14c92d5-fffc-4f71-91e3-a479db5340b56936382104208147771.jpg",
        "variants": (
            {"label": "Kemasan 100gr", "price_delta": 0},
            {"label": "Kemasan 200gr", "price_delta": 10000},
            {"label": "Kemasan 400gr", "price_delta": 20000},
        ),
    },
    {
        "name": "Peyek Kacang Tanah Original",
        "slug": "aday-peyek-kacang-tanah-original",
        "description": "Peyek kacang tanah original dengan resep turun temurun.",
        "price": 15000,
        "weight": 100,
        "image_url": "http://koperasi-umkm.privatedomain.site/media/product_images/scaled_16f32612-a3dd-4d99-9d69-58809a2a5d403038115660286994916.jpg",
        "variants": (
            {"label": "Kemasan 100gr", "price_delta": 0},
            {"label": "Kemasan 200gr", "price_delta": 10000},
            {"label": "Kemasan 400gr", "price_delta": 20000},
        ),
    },
]


class Command(BaseCommand):
    help = "Seed supplier AD&AY Snack dan produknya"

    def add_arguments(self, parser):
        parser.add_argument(
            "--clean",
            action="store_true",
            help="Hapus data supplier yang ada sebelum seeding ulang",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        clean = options.get("clean", False)

        if clean:
            self._clean_supplier_data()

        seller = self._get_or_create_seller()
        self._ensure_store(seller)
        self._seed_category()
        self._seed_products(seller)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeder AD&AY Snack selesai! "
                f"Seller: {seller.email}, Produk: {len(PRODUCTS)} item"
            )
        )

    def _clean_supplier_data(self):
        """Hapus produk dan store supplier AD&AY"""
        Product.objects.filter(seller__email=SUPPLIER_DATA["email"]).delete()
        Store.objects.filter(seller__email=SUPPLIER_DATA["email"]).delete()
        self.stdout.write(self.style.WARNING("Data supplier AD&AY Snack dihapus."))

    def _get_or_create_seller(self) -> User:
        """Buat atau ambil user seller untuk AD&AY Snack"""
        email = SUPPLIER_DATA["email"]

        seller, created = User.objects.get_or_create(
            email=email,
            defaults={
                "username": email.split("@")[0],
                "first_name": SUPPLIER_DATA["nama"].split()[0] if " " in SUPPLIER_DATA["nama"] else SUPPLIER_DATA["nama"],
                "role_id": "seller",
                "is_active": True,
            }
        )

        if created:
            seller.set_password("AD&AYSnack2026!")
            seller.save(update_fields=["password"])
            self.stdout.write(self.style.SUCCESS(f"Seller created: {email}"))
        else:
            self.stdout.write(self.style.WARNING(f"Seller exists: {email}"))

        return seller

    def _ensure_store(self, seller: User) -> None:
        """Buat store untuk AD&AY Snack"""
        store, created = Store.objects.get_or_create(
            seller=seller,
            defaults={
                "name": SUPPLIER_DATA["nama"],
                "description": f"Toko resmi {SUPPLIER_DATA['nama']} - Supplier dari API KOPMAS",
                "supplier_id": SUPPLIER_DATA["id_supplier"],
            }
        )

        action = "created" if created else "updated"
        self.stdout.write(f"Store {action}: {store.name}")

    def _seed_category(self) -> Category:
        """Buat atau update kategori default jika belum ada"""
        category, created = Category.objects.get_or_create(
            slug="makanan",
            defaults={
                "name": "Makanan",
                "icon_key": "food",
                "is_active": True,
            }
        )
        return category

    def _seed_products(self, seller: User):
        """Seed semua produk untuk AD&AY Snack"""
        category = self._seed_category()

        for idx, prod in enumerate(PRODUCTS, start=1):
            product, created = Product.objects.update_or_create(
                slug=prod["slug"],
                defaults={
                    "seller": seller,
                    "category": category,
                    "name": prod["name"],
                    "description": prod["description"],
                    "price": prod["price"],
                    "weight": prod["weight"],
                    "status": "active",
                    "is_featured": True,
                    "views_count": 0,
                    "sales_count": 0,
                }
            )

            action = "created" if created else "updated"
            self.stdout.write(f"  Product {action}: {product.name} - Rp {product.price:,}")

            self._download_and_attach_image(product, prod["image_url"])
            self._seed_variations(product, prod.get("variants", []))

    def _seed_variations(self, product: Product, variants: list) -> None:
        """Create ProductVariation records for a product."""
        if not variants:
            return

        for idx, variant in enumerate(variants):
            variant_name = variant["label"]
            price_delta = variant.get("price_delta", 0)

            # Varian pertama = default
            if idx == 0:
                variant_price = product.price
                is_default = True
            else:
                variant_price = product.price + price_delta
                is_default = False

            ProductVariation.objects.update_or_create(
                product=product,
                variant_name=variant_name,
                defaults={
                    "price": variant_price,
                    "is_default": is_default,
                }
            )
            self.stdout.write(f"    Variation: {variant_name} (default={is_default}, Rp {variant_price:,})")

    def _download_and_attach_image(self, product: Product, image_url: str):
        """Download gambar dari URL dan attach ke produk"""
        if product.images.exists():
            self.stdout.write(f"    Gambar sudah ada, skip.")
            return

        try:
            req = urllib.request.Request(
                image_url,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                image_data = response.read()

            file_name = f"seed/{slugify(product.slug)}.jpg"
            product_image = ProductImage.objects.create(
                product=product,
                image=ContentFile(image_data, name=file_name),
                is_main=True,
                alt_text=product.name,
            )

            self.stdout.write(self.style.SUCCESS(f"    Gambar downloaded dan attached: {file_name}"))

        except Exception as e:
            self.stdout.write(
                self.style.WARNING(f"    Gagal download gambar: {e}")
            )