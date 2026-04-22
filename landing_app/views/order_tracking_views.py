from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import render
from django.utils import timezone
from django.views.generic import View
from panel_admin.models import ProductReview, ProductReviewImage
from .utils import resolve_buyer_order


MAX_REVIEW_IMAGES = 4


class FrontendOrderTrackingView(LoginRequiredMixin, View):
    template_name = "storefront/order_tracking.html"
    login_url = "/auth/login/"

    def build_context(self, order):
        current_step = "packed"
        if order.status == "shipped":
            current_step = "on_the_way"
        elif order.status == "delivered":
            current_step = "done"

        shipped_at = order.shipped_at or order.updated_at or order.created_at
        delivered_at = order.delivered_at
        estimated_text = (
            "Pesanan sudah diterima"
            if delivered_at
            else "1-3 hari kerja"
        )

        return {
            "order": order,
            "order_items": order.items.all(),
            "courier_name": order.courier or "Kurir Reguler",
            "tracking_number": order.tracking_number or order.order_number,
            "estimated_text": estimated_text,
            "ppn_amount": max(int(order.total - order.subtotal - order.shipping_cost), 0),
            "current_step": current_step,
            "shipped_at": shipped_at,
            "delivered_at": delivered_at,
        }

    def get(self, request, order_ref, *args, **kwargs):
        order = resolve_buyer_order(request.user, order_ref)
        return render(request, self.template_name, self.build_context(order))

    def post(self, request, order_ref, *args, **kwargs):
        order = resolve_buyer_order(request.user, order_ref)
        action = request.POST.get("action")

        if action == "confirm_received" and order.status != "delivered":
            order.status = "delivered"
            order.delivered_at = timezone.now()
            order.save(update_fields=["status", "delivered_at", "updated_at"])
            messages.success(request, "Pesanan berhasil dikonfirmasi sebagai diterima.")

        return render(request, self.template_name, self.build_context(order))


class FrontendOrderReviewView(LoginRequiredMixin, View):
    template_name = "storefront/order_review.html"
    login_url = "/auth/login/"

    def get_order(self, order_ref):
        return resolve_buyer_order(self.request.user, order_ref)

    def build_context(self, order, submitted=False, review_rating=0, review_comment=""):
        existing_review = (
            ProductReview.objects.filter(transaction=order)
            .select_related("product")
            .prefetch_related("images")
            .order_by("-created_at")
            .first()
        )

        if existing_review and not review_rating:
            review_rating = existing_review.rating
        if existing_review and not review_comment:
            review_comment = existing_review.review

        existing_review_images = list(existing_review.images.all()) if existing_review else []

        return {
            "order": order,
            "order_items": order.items.all(),
            "review_rating": review_rating,
            "review_comment": review_comment,
            "existing_review_images": existing_review_images,
            "submitted": submitted,
            "reward_points": review_rating * 10 if review_rating else 0,
            "total_orders": self.request.user.orders.count(),
        }

    def get(self, request, order_ref, *args, **kwargs):
        order = self.get_order(order_ref)
        return render(request, self.template_name, self.build_context(order))

    def post(self, request, order_ref, *args, **kwargs):
        order = self.get_order(order_ref)
        review_rating = int(request.POST.get("rating", 0) or 0)
        review_comment = request.POST.get("comment", "").strip()
        uploaded_images = request.FILES.getlist("review_images")

        if review_rating < 1 or review_rating > 5:
            messages.error(request, "Rating wajib dipilih antara 1 sampai 5.")
            return render(
                request,
                self.template_name,
                self.build_context(
                    order,
                    submitted=False,
                    review_rating=review_rating,
                    review_comment=review_comment,
                ),
            )

        if len(uploaded_images) > MAX_REVIEW_IMAGES:
            messages.error(
                request,
                f"Maksimal {MAX_REVIEW_IMAGES} gambar untuk satu ulasan.",
            )
            return render(
                request,
                self.template_name,
                self.build_context(
                    order,
                    submitted=False,
                    review_rating=review_rating,
                    review_comment=review_comment,
                ),
            )

        for image_file in uploaded_images:
            content_type = getattr(image_file, "content_type", "") or ""
            if not content_type.startswith("image/"):
                messages.error(request, "File yang diunggah harus berupa gambar.")
                return render(
                    request,
                    self.template_name,
                    self.build_context(
                        order,
                        submitted=False,
                        review_rating=review_rating,
                        review_comment=review_comment,
                    ),
                )

        for item in order.items.select_related("product"):
            if not item.product_id:
                continue
            review_obj, _ = ProductReview.objects.update_or_create(
                transaction=order,
                product=item.product,
                defaults={
                    "rating": review_rating,
                    "review": review_comment,
                    "status": ProductReview.REVIEW_STATUS_APPROVED,
                },
            )

            if uploaded_images:
                review_obj.images.all().delete()
                for image_file in uploaded_images[:MAX_REVIEW_IMAGES]:
                    if hasattr(image_file, "seek"):
                        image_file.seek(0)
                    ProductReviewImage.objects.create(
                        review=review_obj,
                        image=image_file,
                    )

        messages.success(request, "Ulasan berhasil dikirim.")
        return render(
            request,
            self.template_name,
            self.build_context(
                order,
                submitted=True,
                review_rating=review_rating,
                review_comment=review_comment,
            ),
        )
