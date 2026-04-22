from __future__ import annotations

import os
from itertools import cycle
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from panel_admin.models import Address, Role, Store, User


DEFAULT_PASSWORD = "@SellerDummy2026"
DUMMY_EMAIL_PREFIX = "mitra.store"
DUMMY_EMAIL_SUFFIX = "@dummy.kopmas.local"

BASE_STORE_SEEDS = (
    {"store_name": "Toko Maju Jaya", "owner_name": "Budi Santoso", "district": "Depok"},
    {"store_name": "Toko Berkah", "owner_name": "Siti Rahayu", "district": "Mlati"},
    {"store_name": "Toko Sentosa", "owner_name": "Ahmad Fauzi", "district": "Ngaglik"},
    {"store_name": "Toko Makmur", "owner_name": "Dewi Lestari", "district": "Kalasan"},
    {"store_name": "Toko Abadi", "owner_name": "Eko Prasetyo", "district": "Gamping"},
    {"store_name": "Toko Laris", "owner_name": "Rina Wulandari", "district": "Sleman"},
    {"store_name": "Toko Sejahtera", "owner_name": "Hendra Kusuma", "district": "Prambanan"},
    {"store_name": "Toko Barokah", "owner_name": "Yuliana Putri", "district": "Berbah"},
    {"store_name": "Toko Jaya Abadi", "owner_name": "Surya Darmawan", "district": "Pakem"},
    {"store_name": "Toko Rezeki", "owner_name": "Maya Andriani", "district": "Minggir"},
    {"store_name": "Toko Sukses", "owner_name": "Fajar Nugroho", "district": "Tempel"},
    {"store_name": "Toko Maju Terus", "owner_name": "Novia Sari", "district": "Cangkringan"},
)

AVATAR_SEED_PATHS = (
    "static/album/logo_sleman.png",
    "static/album/logo_forkom.png",
    "static/album/kopmas_forkom.png",
    "static/album/opencash.jpeg",
    "static/album/produk.jpg",
    "static/album/tas_bambu.jpg",
    "static/album/jamu_botol.jpg",
    "static/album/yogurt.jpg",
)


class Command(BaseCommand):
    help = (
        "Seed data toko dummy untuk homepage partner stores. "
        "Sebagian seller sengaja tanpa avatar agar fallback logo default terlihat bervariasi."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--count",
            type=int,
            default=16,
            help="Jumlah toko dummy yang dibuat. Default 16.",
        )
        parser.add_argument(
            "--password",
            type=str,
            default="",
            help="Password akun seller dummy. Jika kosong, pakai env DUMMY_SELLER_PASSWORD atau default internal.",
        )
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Hapus dulu semua toko dummy yang pernah dibuat command ini.",
        )
        parser.add_argument(
            "--without-avatar",
            action="store_true",
            help="Buat semua seller dummy tanpa avatar (memaksa fallback logo default tampil).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        target_count = max(int(options.get("count") or 0), 1)
        without_avatar = bool(options.get("without_avatar"))
        password = self._resolve_password(options)

        self._ensure_seller_role()

        deleted_users = 0
        if options.get("reset"):
            deleted_users = self._reset_dummy_users()

        avatar_sources = self._resolve_avatar_sources()
        avatar_cycle = cycle(avatar_sources) if avatar_sources else None

        created_users = 0
        updated_users = 0
        created_stores = 0
        updated_stores = 0
        assigned_avatars = 0

        for index, seed in enumerate(self._build_seed_entries(target_count), start=1):
            user, user_created = self._upsert_seller(seed=seed, password=password)
            if user_created:
                created_users += 1
            else:
                updated_users += 1

            should_assign_avatar = (
                not without_avatar
                and avatar_cycle is not None
                and (index % 3 != 0)
            )
            if should_assign_avatar and not user.avatar:
                if self._assign_avatar(user=user, source_path=next(avatar_cycle), index=index):
                    assigned_avatars += 1

            store, store_created = self._upsert_store(user=user, seed=seed, index=index)
            if store_created:
                created_stores += 1
            else:
                updated_stores += 1

            self._upsert_store_address(user=user, seed=seed, index=index)

        self.stdout.write(
            self.style.SUCCESS(
                "Seeder toko selesai. "
                f"Reset user dummy: {deleted_users}. "
                f"User created/updated: {created_users}/{updated_users}. "
                f"Store created/updated: {created_stores}/{updated_stores}. "
                f"Avatar ditambahkan: {assigned_avatars}."
            )
        )

    @staticmethod
    def _resolve_password(options) -> str:
        password = (
            str(options.get("password") or "").strip()
            or os.getenv("DUMMY_SELLER_PASSWORD", "").strip()
            or DEFAULT_PASSWORD
        )
        if len(password) < 8:
            raise CommandError("Password seller dummy minimal 8 karakter.")
        return password

    @staticmethod
    def _ensure_seller_role() -> None:
        Role.objects.get_or_create(id="seller", defaults={"name": "Seller"})

    @staticmethod
    def _split_owner_name(owner_name: str) -> tuple[str, str]:
        parts = [part for part in str(owner_name or "").split() if part]
        if not parts:
            return "Mitra", "Toko"
        if len(parts) == 1:
            return parts[0], ""
        return parts[0], " ".join(parts[1:])

    def _build_seed_entries(self, target_count: int) -> list[dict]:
        entries = []
        for raw_index in range(target_count):
            base = BASE_STORE_SEEDS[raw_index % len(BASE_STORE_SEEDS)]
            batch = (raw_index // len(BASE_STORE_SEEDS)) + 1

            store_name = base["store_name"]
            if batch > 1:
                store_name = f"{store_name} {batch}"

            entries.append(
                {
                    "email": f"{DUMMY_EMAIL_PREFIX}{raw_index + 1:02d}{DUMMY_EMAIL_SUFFIX}",
                    "phone": f"08190{raw_index + 1:06d}",
                    "store_name": store_name,
                    "owner_name": base["owner_name"],
                    "district": base["district"],
                }
            )

        return entries

    @staticmethod
    def _reset_dummy_users() -> int:
        queryset = User.objects.filter(
            email__istartswith=DUMMY_EMAIL_PREFIX,
            email__iendswith=DUMMY_EMAIL_SUFFIX,
        )
        total = queryset.count()
        queryset.delete()
        return total

    def _upsert_seller(self, seed: dict, password: str) -> tuple[User, bool]:
        email = seed["email"].lower().strip()
        first_name, last_name = self._split_owner_name(seed["owner_name"])

        user = User.objects.filter(email__iexact=email).first()
        if not user:
            user = User.objects.create_user(
                email=email,
                password=password,
                role_id="seller",
                first_name=first_name,
                last_name=last_name,
                phone=seed["phone"],
                is_verified=True,
                is_active=True,
            )
            return user, True

        changed_fields = []
        if user.role_id != "seller":
            user.role_id = "seller"
            changed_fields.append("role")
        if user.first_name != first_name:
            user.first_name = first_name
            changed_fields.append("first_name")
        if user.last_name != last_name:
            user.last_name = last_name
            changed_fields.append("last_name")
        if user.phone != seed["phone"]:
            user.phone = seed["phone"]
            changed_fields.append("phone")
        if not user.is_verified:
            user.is_verified = True
            changed_fields.append("is_verified")
        if not user.is_active:
            user.is_active = True
            changed_fields.append("is_active")

        user.set_password(password)
        changed_fields.append("password")

        user.save(update_fields=list(dict.fromkeys(changed_fields)))
        return user, False

    @staticmethod
    def _resolve_avatar_sources() -> list[Path]:
        resolved_paths = []
        for relative_path in AVATAR_SEED_PATHS:
            path = Path(settings.BASE_DIR) / relative_path
            if path.exists():
                resolved_paths.append(path)
        return resolved_paths

    @staticmethod
    def _assign_avatar(user: User, source_path: Path, index: int) -> bool:
        if not source_path.exists():
            return False

        with source_path.open("rb") as image_file:
            filename = f"seed_store_{index:02d}{source_path.suffix.lower()}"
            user.avatar.save(filename, File(image_file), save=False)

        user.save(update_fields=["avatar"])
        return True

    @staticmethod
    def _upsert_store(user: User, seed: dict, index: int) -> tuple[Store, bool]:
        defaults = {
            "name": seed["store_name"],
            "description": (
                "Toko mitra dummy untuk simulasi homepage partner stores KOPMAS Shop."
            ),
            "supplier_id": f"SUP-DUMMY-{index:03d}",
        }

        store, created = Store.objects.get_or_create(seller=user, defaults=defaults)
        if created:
            return store, True

        changed_fields = []
        if store.name != defaults["name"]:
            store.name = defaults["name"]
            changed_fields.append("name")
        if store.description != defaults["description"]:
            store.description = defaults["description"]
            changed_fields.append("description")
        if store.supplier_id != defaults["supplier_id"]:
            store.supplier_id = defaults["supplier_id"]
            changed_fields.append("supplier_id")
        if changed_fields:
            store.save(update_fields=changed_fields)

        return store, False

    @staticmethod
    def _upsert_store_address(user: User, seed: dict, index: int) -> None:
        first_name, last_name = Command._split_owner_name(seed["owner_name"])
        recipient_name = " ".join(part for part in [first_name, last_name] if part).strip()

        Address.objects.update_or_create(
            user=user,
            label="Alamat Toko",
            defaults={
                "recipient_name": recipient_name or "Pemilik Toko",
                "recipient_phone": seed["phone"],
                "address": f"Jl. Mitra UMKM No. {index}, {seed['district']}",
                "province": "DI Yogyakarta",
                "city": "Sleman",
                "sub_district": seed["district"],
                "village": "Trimulyo",
                "postal_code": f"55{index:03d}",
                "is_default": True,
            },
        )
