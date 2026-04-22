from __future__ import annotations

from pathlib import Path
import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Avg
from django.utils import timezone

from panel_admin.models import Order, Product, ProductReview, ProductReviewImage, Role, User


DUMMY_BUYER_PASSWORD = "@BuyerDummy2026"

DUMMY_BUYER_LOCALPARTS = (
    "wulandari_",
    "agista_",
    "nabilah_r",
    "fajar_pratama",
    "lina_safitri",
    "rio_mahendra",
    "dewi_lestari",
    "haikal_putra",
    "mega_ananda",
    "nanda_prakoso",
    "salsa_putri",
    "yusuf_hidayat",
    "anita_wulandari",
    "bagus_hermawan",
    "vita_rahma",
)

DUMMY_REVIEW_TEXTS = {
    5: (
        "Kualitas produk sangat bagus, rasa tetap konsisten dan kemasan rapi.",
        "Pengiriman cepat dan barang sesuai deskripsi. Recommended.",
        "Sudah repeat order beberapa kali, selalu puas dengan hasilnya.",
        "Harga sepadan dengan kualitas. Cocok untuk stok rumah dan usaha kecil.",
        "Seller responsif, produk datang aman, rasa enak dan tidak mengecewakan.",
    ),
    4: (
        "Produk bagus dan layak dibeli, pengiriman juga cukup cepat.",
        "Secara keseluruhan memuaskan, hanya kemasan luar sedikit penyok.",
        "Rasa enak dan kualitas oke, akan beli lagi untuk kebutuhan bulanan.",
        "Barang sesuai foto, pelayanan penjual baik dan informatif.",
        "Cukup puas dengan pembelian kali ini, nilai plus di kualitas produk.",
    ),
    3: (
        "Produk cukup baik, semoga varian rasa bisa lebih banyak lagi.",
        "Masih oke untuk harga segini, pengiriman agak terlambat sedikit.",
        "Kualitas standar, tetap bisa dipakai untuk kebutuhan harian.",
    ),
}

DUMMY_REVIEW_IMAGE_FILENAMES = (
    "abon_salmon.jpg",
    "produk.jpg",
    "jamu_botol.jpg",
    "tas_bambu.jpg",
)


class Command(BaseCommand):
    help = (
        "Seed ulasan dummy untuk halaman detail produk. "
        "Akan membuat buyer dan order dummy agar nama user review tampil di UI, "
        "termasuk contoh review dengan foto."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--slug",
            type=str,
            default="",
            help="Slug produk target. Jika kosong, pakai produk aktif paling unggul/terbaru.",
        )
        parser.add_argument(
            "--product-id",
            type=str,
            default="",
            help="ID produk target (opsional, prioritas lebih tinggi dari slug).",
        )
        parser.add_argument(
            "--count",
            type=int,
            default=12,
            help="Jumlah ulasan dummy yang dibuat. Default 12.",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Hapus ulasan lama untuk produk target sebelum seed.",
        )
        parser.add_argument(
            "--random-seed",
            type=int,
            default=2026,
            help="Seed random untuk hasil yang konsisten. Default 2026.",
        )
        parser.add_argument(
            "--media-count",
            type=int,
            default=3,
            help="Jumlah review yang diberi foto contoh. Default 3.",
        )
        parser.add_argument(
            "--media-per-review",
            type=int,
            default=1,
            help="Jumlah foto per review yang dipilih untuk contoh. Default 1 (maks 4).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        count = max(int(options.get("count") or 0), 1)
        rng = random.Random(int(options.get("random_seed") or 2026))
        media_count_requested = max(int(options.get("media_count") or 0), 0)
        media_count = min(media_count_requested, count)
        media_per_review = min(max(int(options.get("media_per_review") or 1), 1), 4)
        media_source_paths = self._resolve_review_media_sources()

        if media_count and not media_source_paths:
            self.stdout.write(
                self.style.WARNING(
                    "Foto contoh tidak ditemukan. Seeder tetap jalan tanpa review bergambar."
                )
            )

        self._ensure_buyer_role()
        product = self._resolve_product(
            product_id=str(options.get("product_id") or "").strip(),
            slug=str(options.get("slug") or "").strip(),
        )

        if options.get("reset"):
            deleted, _ = ProductReview.objects.filter(product=product).delete()
            self.stdout.write(f"Ulasan lama dihapus: {deleted}")

        buyers = self._ensure_dummy_buyers(target_count=min(max(count, 8), 40))
        media_review_indexes = (
            set(rng.sample(range(count), media_count)) if media_count > 0 else set()
        )

        created_reviews = 0
        created_reviews_with_media = 0
        created_media_files = 0
        for index in range(count):
            buyer = buyers[index % len(buyers)]
            rating = self._pick_rating(rng)
            review_text = self._pick_review_text(rating, rng)

            order = self._create_dummy_order(product=product, buyer=buyer, rng=rng)

            review = ProductReview.objects.create(
                transaction=order,
                product=product,
                rating=rating,
                review=review_text,
                status=ProductReview.REVIEW_STATUS_APPROVED,
            )

            # Geser tanggal ulasan ke masa lampau agar tampil lebih natural.
            created_at = timezone.now() - timedelta(
                days=rng.randint(1, 220),
                hours=rng.randint(0, 23),
                minutes=rng.randint(0, 59),
            )
            ProductReview.objects.filter(pk=review.pk).update(created_at=created_at)

            if index in media_review_indexes and media_source_paths:
                attached_images = self._attach_review_images(
                    review=review,
                    rng=rng,
                    media_source_paths=media_source_paths,
                    media_per_review=media_per_review,
                )
                if attached_images:
                    created_reviews_with_media += 1
                    created_media_files += attached_images

            created_reviews += 1

        stats = ProductReview.objects.filter(product=product).aggregate(
            avg_rating=Avg("rating")
        )
        total_reviews = ProductReview.objects.filter(product=product).count()

        product.sales_count = max(product.sales_count, total_reviews)
        product.views_count = max(product.views_count, total_reviews * 3)
        product.save(update_fields=["sales_count", "views_count"])

        self.stdout.write(
            self.style.SUCCESS(
                "Seeder ulasan selesai. "
                f"Produk: {product.slug} | Tambahan ulasan: {created_reviews} | "
                f"Review dengan foto: {created_reviews_with_media} | Total foto: {created_media_files} | "
                f"Total ulasan: {total_reviews} | "
                f"Rata-rata rating: {round(stats['avg_rating'] or 0, 1)}"
            )
        )

    def _ensure_buyer_role(self) -> None:
        Role.objects.get_or_create(id="buyer", defaults={"name": "Buyer"})

    def _resolve_product(self, product_id: str, slug: str) -> Product:
        queryset = Product.objects.filter(status="active").select_related("seller")

        if product_id:
            product = queryset.filter(pk=product_id).first()
            if not product:
                raise CommandError(f"Produk dengan id '{product_id}' tidak ditemukan.")
            return product

        if slug:
            product = queryset.filter(slug=slug).first()
            if not product:
                raise CommandError(f"Produk dengan slug '{slug}' tidak ditemukan.")
            return product

        product = queryset.order_by("-is_featured", "-created_at").first()
        if not product:
            raise CommandError(
                "Belum ada produk aktif untuk di-seed. Jalankan seed_catalog atau seed_product_detail_demo terlebih dahulu."
            )
        return product

    def _ensure_dummy_buyers(self, target_count: int) -> list[User]:
        buyers: list[User] = []

        localparts = list(DUMMY_BUYER_LOCALPARTS)
        while len(localparts) < target_count:
            localparts.append(f"pembeli_dummy_{len(localparts) + 1}")

        for index, localpart in enumerate(localparts[:target_count], start=1):
            email = f"{localpart}@dummy.kopmas.local"
            buyer = User.objects.filter(email__iexact=email).first()

            if not buyer:
                buyer = User.objects.create_user(
                    email=email,
                    password=DUMMY_BUYER_PASSWORD,
                    role_id="buyer",
                    first_name=localpart.replace("_", " ").title(),
                    phone=self._build_phone(index),
                    is_verified=True,
                )
            else:
                changed_fields = []
                if buyer.role_id != "buyer":
                    buyer.role_id = "buyer"
                    changed_fields.append("role")
                if not buyer.phone:
                    buyer.phone = self._build_phone(index)
                    changed_fields.append("phone")
                if not buyer.is_verified:
                    buyer.is_verified = True
                    changed_fields.append("is_verified")
                if changed_fields:
                    buyer.save(update_fields=changed_fields)

            buyers.append(buyer)

        return buyers

    @staticmethod
    def _build_phone(index: int) -> str:
        return f"08123{index:06d}"

    @staticmethod
    def _pick_rating(rng: random.Random) -> int:
        # Distribusi rating condong positif agar tampilan etalase lebih menarik.
        pick = rng.random()
        if pick < 0.58:
            return 5
        if pick < 0.90:
            return 4
        return 3

    @staticmethod
    def _pick_review_text(rating: int, rng: random.Random) -> str:
        text_pool = DUMMY_REVIEW_TEXTS.get(rating) or DUMMY_REVIEW_TEXTS[4]
        return rng.choice(text_pool)

    def _resolve_review_media_sources(self) -> list[Path]:
        resolved: list[Path] = []
        seen: set[str] = set()

        base_dirs = (
            Path(settings.BASE_DIR) / "static" / "storefront" / "album",
            Path(settings.BASE_DIR) / "static" / "album",
        )

        for base_dir in base_dirs:
            for filename in DUMMY_REVIEW_IMAGE_FILENAMES:
                source_path = base_dir / filename
                if not source_path.exists():
                    continue

                source_key = str(source_path.resolve())
                if source_key in seen:
                    continue

                resolved.append(source_path)
                seen.add(source_key)

        return resolved

    def _attach_review_images(
        self,
        review: ProductReview,
        rng: random.Random,
        media_source_paths: list[Path],
        media_per_review: int,
    ) -> int:
        if not media_source_paths:
            return 0

        selected_count = min(media_per_review, len(media_source_paths))
        selected_paths = (
            rng.sample(media_source_paths, selected_count)
            if len(media_source_paths) > selected_count
            else list(media_source_paths)
        )

        attached = 0
        for index, source_path in enumerate(selected_paths, start=1):
            with source_path.open("rb") as image_file:
                ProductReviewImage.objects.create(
                    review=review,
                    image=File(
                        image_file,
                        name=(
                            f"reviews/seed-{review.id}-{index}"
                            f"{source_path.suffix.lower()}"
                        ),
                    ),
                )
            attached += 1

        return attached

    def _create_dummy_order(self, product: Product, buyer: User, rng: random.Random) -> Order:
        final_price = Decimal(product.final_price or 0)
        shipping_cost = Decimal("0.00")
        discount = Decimal("0.00")

        delivered_at = timezone.now() - timedelta(days=rng.randint(1, 200))
        shipped_at = delivered_at - timedelta(days=1)
        paid_at = shipped_at - timedelta(hours=8)

        return Order.objects.create(
            buyer=buyer,
            seller=product.seller,
            status="delivered",
            payment_status="paid",
            shipping_address="Jl. Kaliurang KM 7, Sleman",
            shipping_city="Sleman",
            shipping_sub_district="Depok",
            shipping_village="Caturtunggal",
            shipping_province="DI Yogyakarta",
            shipping_postal_code="55281",
            recipient_name=self._recipient_name_from_email(buyer.email),
            recipient_phone=buyer.phone or "081230000000",
            subtotal=final_price,
            shipping_cost=shipping_cost,
            discount=discount,
            total=final_price + shipping_cost - discount,
            tracking_number=f"DUMMY{rng.randint(1000000, 9999999)}",
            courier="JNE",
            notes="Order dummy untuk data ulasan produk.",
            paid_at=paid_at,
            shipped_at=shipped_at,
            delivered_at=delivered_at,
        )

    @staticmethod
    def _recipient_name_from_email(email: str) -> str:
        localpart = (email or "pengguna").split("@")[0]
        return localpart.replace("_", " ").strip().title() or "Pengguna"
