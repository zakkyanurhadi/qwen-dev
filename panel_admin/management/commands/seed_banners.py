from django.core.management.base import BaseCommand

from panel_admin.models import Banner


class Command(BaseCommand):
    def handle(self, *args, **options):
        banners = [
            {
                "title": "Promo Makanan & Minuman",
                "image": "banners/slide-1.png",
                "link": "/search",
                "order": 1,
            },
            {
                "title": "Produk Fashion & Kerajinan",
                "image": "banners/slide-2.png",
                "link": "/search",
                "order": 2,
            },
        ]

        created = 0
        for data in banners:
            obj, was_created = Banner.objects.get_or_create(
                title=data["title"],
                defaults={
                    "image": data["image"],
                    "link": data["link"],
                    "order": data["order"],
                    "is_active": True,
                },
            )
            if was_created:
                created += 1
                self.stdout.write(f"Created banner: {obj.title}")
            else:
                self.stdout.write(f"Already exists: {obj.title}")

        self.stdout.write(self.style.SUCCESS(f"Done. {created} banner(s) created."))
