from __future__ import annotations

import os
from itertools import cycle, islice, product
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from panel_admin.models import Category, Product, ProductImage, ProductVariation, Store, User


DEFAULT_SELLER_EMAIL = "zakyjr000@gmail.com"
DEFAULT_SELLER_PHONE = "08156626372"
DEFAULT_SELLER_PASSWORD = "@Seller2026"

# Seller kedua untuk distribusi produk
SECONDARY_SELLER_EMAIL = "zakygamers280605@gmail.com"
SECONDARY_SELLER_PHONE = "089603905556"

SELLERS = [
    {"email": DEFAULT_SELLER_EMAIL, "phone": DEFAULT_SELLER_PHONE, "name": "Seller Utama"},
    {"email": SECONDARY_SELLER_EMAIL, "phone": SECONDARY_SELLER_PHONE, "name": "AD&AY Snack"},
]

CATALOG_SEEDS = (
    {
        "name": "Makanan",
        "slug": "makanan",
        "icon_key": "food",
        "images": (
            "static/album/abon_salmon.jpg",
            "static/album/produk.jpg",
            "static/album/produk1.png",
        ),
        "variants": (
            {"label": "Kemasan 100gr", "price_delta": 0, "weight_delta": 100},
            {"label": "Kemasan 250gr", "price_delta": 18000, "weight_delta": 250},
            {"label": "Paket Keluarga", "price_delta": 42000, "weight_delta": 500},
        ),
        "products": (
            {
                "name": "Abon Salmon Premium",
                "description": "Abon ikan gurih dengan bumbu rempah khas UMKM Sleman, cocok untuk lauk praktis sehari-hari.",
                "price": 38000,
                "weight": 100,
            },
            {
                "name": "Keripik Pisang Cokelat",
                "description": "Keripik pisang renyah dengan balutan rasa cokelat, cocok untuk camilan harian dan hampers.",
                "price": 22000,
                "weight": 100,
            },
            {
                "name": "Brownies Kukus Cokelat",
                "description": "Brownies lembut dengan tekstur moist dan aroma cokelat pekat untuk sajian keluarga.",
                "price": 28000,
                "weight": 180,
            },
            {
                "name": "Sambal Bawang Rumahan",
                "description": "Sambal bawang pedas gurih dengan racikan cabai segar, cocok untuk lauk dan nasi hangat.",
                "price": 19000,
                "weight": 120,
            },
            {
                "name": "Peyek Kacang Renyah",
                "description": "Peyek kacang tipis dan renyah dengan cita rasa gurih tradisional.",
                "price": 17000,
                "weight": 90,
            },
            {
                "name": "Bakpia Ubi Ungu",
                "description": "Bakpia dengan isian ubi ungu manis legit, dibuat fresh untuk penjualan oleh-oleh lokal.",
                "price": 26000,
                "weight": 150,
            },
        ),
    },
    {
        "name": "Minuman",
        "slug": "minuman",
        "icon_key": "drink",
        "images": (
            "static/album/jamu_botol.jpg",
            "static/album/yogurt.jpg",
            "static/album/Etasium_Platinum_gula_aren.jpg",
        ),
        "variants": (
            {"label": "Botol 250ml", "price_delta": 0, "weight_delta": 250},
            {"label": "Botol 500ml", "price_delta": 9000, "weight_delta": 500},
            {"label": "Paket 6 Botol", "price_delta": 42000, "weight_delta": 1500},
        ),
        "products": (
            {
                "name": "Jamu Botol Kunyit Asam",
                "description": "Minuman herbal siap minum dengan rasa segar dan komposisi rempah alami.",
                "price": 12000,
                "weight": 250,
            },
            {
                "name": "Yogurt Stroberi Probiotik",
                "description": "Yogurt lokal creamy dengan kultur probiotik aktif dan rasa stroberi yang ringan.",
                "price": 15000,
                "weight": 250,
            },
            {
                "name": "Kopi Aren Tubruk",
                "description": "Kopi robusta dengan gula aren dan aroma sangrai khas untuk penggemar kopi tradisional.",
                "price": 18000,
                "weight": 250,
            },
            {
                "name": "Sirup Rosella Asli",
                "description": "Sirup rosella manis-asam yang cocok disajikan dingin untuk usaha minuman.",
                "price": 20000,
                "weight": 250,
            },
            {
                "name": "Susu Jahe Rempah",
                "description": "Minuman jahe hangat dengan campuran rempah alami dan rasa susu yang lembut.",
                "price": 16000,
                "weight": 250,
            },
            {
                "name": "Teh Serai Madu",
                "description": "Teh herbal serai dengan madu alami, cocok untuk relaksasi dan konsumsi harian.",
                "price": 14000,
                "weight": 250,
            },
        ),
    },
    {
        "name": "Craft",
        "slug": "craft",
        "icon_key": "craft",
        "images": (
            "static/album/tas_bambu.jpg",
            "static/album/desain.jpg",
            "static/album/produk1.png",
        ),
        "variants": (
            {"label": "Ukuran S", "price_delta": 0, "weight_delta": 150},
            {"label": "Ukuran M", "price_delta": 15000, "weight_delta": 250},
            {"label": "Ukuran L", "price_delta": 30000, "weight_delta": 400},
        ),
        "products": (
            {
                "name": "Tas Bambu Anyaman",
                "description": "Tas handmade dari anyaman bambu dengan finishing rapi untuk fashion kasual dan souvenir.",
                "price": 65000,
                "weight": 250,
            },
            {
                "name": "Keranjang Rotan Serbaguna",
                "description": "Keranjang rotan multifungsi untuk hampers, dekorasi rumah, atau display produk.",
                "price": 54000,
                "weight": 200,
            },
            {
                "name": "Lilin Aromaterapi Handmade",
                "description": "Lilin aroma terapi dengan kemasan estetik yang cocok untuk hadiah dan dekorasi.",
                "price": 32000,
                "weight": 120,
            },
            {
                "name": "Hiasan Dinding Makrame",
                "description": "Dekorasi dinding makrame buatan tangan dengan desain minimalis dan nuansa natural.",
                "price": 47000,
                "weight": 160,
            },
            {
                "name": "Vas Kayu Dekoratif",
                "description": "Vas kayu dekoratif untuk meja tamu, etalase produk, atau interior cafe.",
                "price": 39000,
                "weight": 180,
            },
            {
                "name": "Souvenir Gantungan Kunci Resin",
                "description": "Gantungan kunci resin custom untuk souvenir acara, komunitas, dan branding UMKM.",
                "price": 18000,
                "weight": 80,
            },
        ),
    },
    {
        "name": "Fashion & Aksesoris",
        "slug": "fashion-aksesoris",
        "icon_key": "fashion",
        "images": (
            "static/album/mukena.jpg",
            "static/album/daster_motif.jpg",
            "static/album/produk1.png",
        ),
        "variants": (
            {"label": "Ukuran S", "price_delta": 0, "weight_delta": 180},
            {"label": "Ukuran M", "price_delta": 12000, "weight_delta": 220},
            {"label": "Ukuran L", "price_delta": 24000, "weight_delta": 260},
        ),
        "products": (
            {
                "name": "Mukenah Katun Premium",
                "description": "Mukenah nyaman dengan bahan katun adem, cocok untuk penggunaan harian dan hadiah.",
                "price": 95000,
                "weight": 300,
            },
            {
                "name": "Daster Motif Harian",
                "description": "Daster rumahan dengan potongan longgar dan motif cerah untuk aktivitas santai.",
                "price": 55000,
                "weight": 220,
            },
            {
                "name": "Hijab Voal Polos",
                "description": "Hijab voal ringan, mudah dibentuk, dan cocok dipakai untuk aktivitas formal maupun casual.",
                "price": 28000,
                "weight": 90,
            },
            {
                "name": "Tote Bag Batik",
                "description": "Tas serbaguna dengan aksen batik lokal yang cocok untuk belanja dan aktivitas sehari-hari.",
                "price": 48000,
                "weight": 160,
            },
            {
                "name": "Dompet Rajut Handmade",
                "description": "Dompet rajut dengan detail handmade untuk penyimpanan uang, kartu, dan aksesori kecil.",
                "price": 36000,
                "weight": 110,
            },
            {
                "name": "Gelang Manik Etnik",
                "description": "Gelang aksesoris dengan sentuhan etnik yang cocok sebagai pelengkap fashion kasual.",
                "price": 21000,
                "weight": 50,
            },
        ),
    },
    {
        "name": "Pertanian",
        "slug": "pertanian",
        "icon_key": "agriculture",
        "images": (
            "static/album/produk.jpg",
            "static/album/Etasium_Platinum_gula_aren.jpg",
            "static/album/produk1.png",
        ),
        "variants": (
            {"label": "Paket 1 Kg", "price_delta": 0, "weight_delta": 1000},
            {"label": "Paket 2 Kg", "price_delta": 12000, "weight_delta": 2000},
            {"label": "Paket 5 Kg", "price_delta": 42000, "weight_delta": 5000},
        ),
        "products": (
            {
                "name": "Beras Organik Sleman",
                "description": "Beras organik premium dari petani lokal dengan tekstur pulen dan aroma alami.",
                "price": 28000,
                "weight": 1000,
            },
            {
                "name": "Cabai Rawit Segar",
                "description": "Cabai rawit segar hasil panen harian untuk kebutuhan rumah tangga dan usaha kuliner.",
                "price": 24000,
                "weight": 1000,
            },
            {
                "name": "Pakcoy Hidroponik",
                "description": "Sayuran pakcoy segar budidaya hidroponik, bersih dan siap olah.",
                "price": 15000,
                "weight": 1000,
            },
            {
                "name": "Bibit Cabai Unggul",
                "description": "Bibit cabai siap tanam dengan tingkat tumbuh baik untuk pekarangan dan kebun kecil.",
                "price": 18000,
                "weight": 1000,
            },
            {
                "name": "Pupuk Organik Padat",
                "description": "Pupuk organik padat untuk membantu pertumbuhan tanaman hortikultura dan tanaman hias.",
                "price": 22000,
                "weight": 1000,
            },
            {
                "name": "Madu Ternak Hutan",
                "description": "Madu lokal murni hasil peternak binaan UMKM dengan rasa manis alami.",
                "price": 35000,
                "weight": 1000,
            },
        ),
    },
    {
        "name": "Jasa",
        "slug": "jasa",
        "icon_key": "service",
        "images": (
            "static/album/desain.jpg",
            "static/album/produk1.png",
            "static/album/RST.png",
        ),
        "variants": (
            {"label": "Paket Basic", "price_delta": 0, "weight_delta": 0},
            {"label": "Paket Standard", "price_delta": 75000, "weight_delta": 0},
            {"label": "Paket Premium", "price_delta": 175000, "weight_delta": 0},
        ),
        "products": (
            {
                "name": "Jasa Desain Logo UMKM",
                "description": "Layanan desain logo untuk pelaku UMKM dengan hasil file siap pakai untuk promosi.",
                "price": 125000,
                "weight": 0,
            },
            {
                "name": "Jasa Foto Produk",
                "description": "Pemotretan produk untuk katalog marketplace, media sosial, dan banner promosi.",
                "price": 150000,
                "weight": 0,
            },
            {
                "name": "Jasa Admin Marketplace",
                "description": "Bantuan kelola katalog, stok, dan optimasi tampilan toko di marketplace.",
                "price": 200000,
                "weight": 0,
            },
            {
                "name": "Jasa Pembuatan Konten",
                "description": "Pembuatan caption, poster, dan konten promosi digital untuk akun usaha.",
                "price": 175000,
                "weight": 0,
            },
            {
                "name": "Jasa Paket Branding UMKM",
                "description": "Paket branding untuk kemasan, identitas visual, dan materi promosi usaha kecil.",
                "price": 250000,
                "weight": 0,
            },
            {
                "name": "Jasa Pelatihan Digital Marketing",
                "description": "Sesi pendampingan pemasaran digital untuk meningkatkan jangkauan dan penjualan UMKM.",
                "price": 300000,
                "weight": 0,
            },
        ),
    },
)


class Command(BaseCommand):
    help = "Seed kategori default dan dummy product per kategori untuk satu atau lebih seller."

    def add_arguments(self, parser):
        parser.add_argument(
            "--seller-email",
            type=str,
            default=DEFAULT_SELLER_EMAIL,
            help="Email seller pemilik produk dummy.",
        )
        parser.add_argument(
            "--seller-phone",
            type=str,
            default=DEFAULT_SELLER_PHONE,
            help="Nomor HP seller pemilik produk dummy.",
        )
        parser.add_argument(
            "--seller-password",
            type=str,
            default="",
            help=(
                "Password seller untuk login akun dummy. "
                "Jika kosong, akan memakai env SELLER_PASSWORD atau default internal."
            ),
        )
        parser.add_argument(
            "--products-per-category",
            type=int,
            default=18,
            help="Jumlah dummy product per kategori. Default 18.",
        )
        parser.add_argument(
            "--seed-all",
            action="store_true",
            help="Seed untuk SEMUA seller yang terdaftar di SELLERS.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        sellers_to_seed = []

        # Jika --seed-all, gunakan semua seller dari SELLERS
        if options.get("seed_all"):
            sellers_to_seed = SELLERS
        else:
            # Seed hanya seller yang ditentukan
            sellers_to_seed = [{
                "email": str(options.get("seller_email") or "").strip().lower() or DEFAULT_SELLER_EMAIL,
                "phone": str(options.get("seller_phone") or "").strip() or DEFAULT_SELLER_PHONE,
                "name": "Seller Utama"
            }]

        seller_password = self._resolve_seller_password(options)
        total_categories = self._seed_categories()
        total_products_all = 0

        for seller_info in sellers_to_seed:
            seller = self._resolve_or_create_seller(
                email=seller_info["email"],
                phone=seller_info["phone"],
                name=seller_info["name"],
            )
            self._ensure_login_password(seller, seller_password)
            self._ensure_store(seller, seller_info["name"])

            total_products = self._seed_products(
                seller=seller,
                products_per_category=max(int(options["products_per_category"]), 1),
            )
            total_products_all += total_products

            self.stdout.write(
                self.style.SUCCESS(
                    f"  → {seller.email}: {total_products} produk"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeder katalog selesai. Total seller: {len(sellers_to_seed)}. "
                f"Password: {seller_password}. "
                f"Kategori aktif: {total_categories}. Total product: {total_products_all}."
            )
        )

    def _resolve_or_create_seller(self, email: str, phone: str, name: str) -> User:
        """Buat seller baru jika belum ada."""
        seller = None
        if email:
            seller = User.objects.filter(email__iexact=email, role_id="seller").first()
        if not seller and phone:
            seller = User.objects.filter(phone=phone, role_id="seller").first()

        if not seller:
            # Buat seller baru
            seller = User.objects.create(
                email=email,
                username=email.split("@")[0],
                role_id="seller",
                first_name=name.split()[0] if " " in name else name,
                is_active=True,
            )
            self.stdout.write(self.style.SUCCESS(f"Seller baru dibuat: {email}"))

        return seller

    @staticmethod
    def _resolve_seller_password(options) -> str:
        password = (
            str(options.get("seller_password") or "").strip()
            or os.getenv("SELLER_PASSWORD", "").strip()
            or DEFAULT_SELLER_PASSWORD
        )
        if len(password) < 8:
            raise CommandError("Password seller minimal 8 karakter.")
        return password

    def _ensure_login_password(self, seller: User, password: str) -> None:
        seller.set_password(password)
        seller.save(update_fields=["password"])
        self.stdout.write(f"Password seller diset ulang untuk login manual: {seller.email}")

    def _ensure_store(self, seller: User, store_name: str = "") -> None:
        if not store_name:
            store_name = " ".join(
                part for part in [seller.first_name, seller.last_name] if str(part).strip()
            ).strip() or seller.email.split("@")[0]

        store, created = Store.objects.get_or_create(
            seller=seller,
            defaults={
                "name": store_name,
                "description": f"Toko untuk {store_name} - Data dummy KOPMAS Shop.",
                "supplier_id": str(seller.id),
            },
        )

        updated_fields = []
        if not store.name:
            store.name = store_name
            updated_fields.append("name")
        if not store.description:
            store.description = f"Toko untuk {store_name} - Data dummy KOPMAS Shop."
            updated_fields.append("description")
        if not store.supplier_id:
            store.supplier_id = str(seller.id)
            updated_fields.append("supplier_id")
        if updated_fields:
            store.save(update_fields=updated_fields)

        action = "dibuat" if created else "dipakai"
        self.stdout.write(f"  Store {action}: {store.name}")

    def _seed_categories(self) -> int:
        total = 0
        for item in CATALOG_SEEDS:
            category, created = Category.objects.update_or_create(
                slug=item["slug"],
                defaults={
                    "name": item["name"],
                    "icon_key": item["icon_key"],
                    "is_active": True,
                },
            )
            total += 1
            self.stdout.write(
                f"Kategori {category.slug}: {'created' if created else 'updated'}"
            )
        return total

    def _seed_products(self, seller: User, products_per_category: int) -> int:
        total_seeded = 0

        for category_seed in CATALOG_SEEDS:
            category = Category.objects.get(slug=category_seed["slug"])
            combinations = list(
                islice(
                    product(category_seed["products"], category_seed["variants"]),
                    products_per_category,
                )
            )
            image_cycle = cycle(category_seed["images"])

            for sequence, (base_product, variant) in enumerate(combinations, start=1):
                name = f"{base_product['name']} {variant['label']}"
                slug = self._build_product_slug(category.slug, sequence, name)
                product_obj, created = Product.objects.update_or_create(
                    slug=slug,
                    defaults={
                        "seller": seller,
                        "category": category,
                        "name": name,
                        "description": base_product["description"],
                        "price": base_product["price"] + variant["price_delta"],
                        "weight": base_product["weight"] + variant["weight_delta"],
                        "status": "active",
                        "is_featured": sequence <= 2,
                        "views_count": sequence * 7,
                        "sales_count": max(0, (products_per_category + 1) - sequence),
                    },
                )
                self._ensure_main_image(product_obj, next(image_cycle))
                self._seed_variations(product_obj, category_seed["variants"])
                total_seeded += 1
                self.stdout.write(
                    f"Product {category.slug} #{sequence}: {'created' if created else 'updated'}"
                )

        return total_seeded

    def _ensure_main_image(self, product: Product, relative_path: str) -> None:
        source_path = Path(settings.BASE_DIR) / relative_path
        if not source_path.exists():
            self.stdout.write(self.style.WARNING(f"    Gambar tidak ditemukan: {relative_path}"))
            return

        # Delete existing images
        product.images.all().delete()

        with source_path.open("rb") as image_file:
            ProductImage.objects.create(
                product=product,
                image=File(image_file, name=f"seed/{slugify(product.slug)}{source_path.suffix.lower()}"),
                is_main=True,
                alt_text=product.name,
            )

    @staticmethod
    def _build_product_slug(category_slug: str, sequence: int, name: str) -> str:
        base_slug = slugify(name) or "produk"
        max_length = Product._meta.get_field("slug").max_length or 50
        prefix = f"{category_slug}-{sequence:02d}-"
        allowed_base_length = max(max_length - len(prefix), 1)
        return f"{prefix}{base_slug[:allowed_base_length]}".strip("-")

    def _seed_variations(self, product: Product, variants: list) -> None:
        """Create ProductVariation records for a product.
        - Varian pertama = default (harga = product.price)
        - Varian lain = harga = product.price + price_delta
        """
        for idx, variant in enumerate(variants):
            variant_name = variant["label"]
            price_delta = variant.get("price_delta", 0)

            if idx == 0:
                # Varian default - harga = harga produk dasar
                variant_price = product.price
                is_default = True
            else:
                # Varian dengan tambahan harga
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
