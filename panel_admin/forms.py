from django import forms
from django.core.exceptions import ValidationError
from urllib.parse import urlparse

from PIL import Image, UnidentifiedImageError

from panel_admin.models import Banner


class BannerForm(forms.ModelForm):
    RATIO_WIDTH = 2330
    RATIO_HEIGHT = 1000
    RATIO_LABEL = "2.33:1"
    RATIO_TOLERANCE = 0.015
    MIN_WIDTH = 2330
    MIN_HEIGHT = 1000

    image = forms.ImageField(required=False)

    class Meta:
        model = Banner
        fields = ["title", "image", "link", "order", "is_active"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "custom-input", "placeholder": "Judul banner"}),
            "link": forms.TextInput(
                attrs={
                    "class": "custom-input",
                    "placeholder": "/products/slug/ atau https://domain.com/produk/slug/",
                }
            ),
            "order": forms.NumberInput(attrs={"class": "custom-input", "min": 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["image"].required = False

    def clean_image(self):
        image = self.cleaned_data.get("image")

        if not image:
            if self.instance and self.instance.pk:
                return image
            raise ValidationError("Gambar banner wajib diisi.")

        try:
            image_obj = Image.open(image)
            width, height = image_obj.size
        except (UnidentifiedImageError, OSError):
            raise ValidationError("File gambar tidak valid.")
        finally:
            if hasattr(image, "seek"):
                image.seek(0)

        if width < self.MIN_WIDTH or height < self.MIN_HEIGHT:
            raise ValidationError(
                f"Ukuran minimal banner adalah {self.MIN_WIDTH}x{self.MIN_HEIGHT}px."
            )

        target_ratio = self.RATIO_WIDTH / self.RATIO_HEIGHT
        current_ratio = width / height if height else 0
        if height == 0 or abs(current_ratio - target_ratio) > self.RATIO_TOLERANCE:
            raise ValidationError(
                f"Rasio banner harus {self.RATIO_LABEL}. "
                "Silakan crop gambar terlebih dahulu."
            )

        return image

    def clean_link(self):
        link = (self.cleaned_data.get("link") or "").strip()
        if not link:
            return None

        parsed = urlparse(link)
        if parsed.scheme and parsed.netloc:
            return link

        if link.startswith("/"):
            return link

        if not parsed.scheme and not parsed.netloc:
            return "/" + link.lstrip("/")

        raise ValidationError(
            "Link tujuan harus berupa path internal (contoh: /products/slug/) "
            "atau URL lengkap (contoh: https://domain.com/produk/slug/)."
        )
