from django.db import transaction

from panel_admin.models import Cart, CartItem


def get_active_cart(request, create=True, consolidate=True):
    """
    Ambil cart aktif user/session secara aman meski ada cart duplikat.

    Jika ditemukan lebih dari satu cart, cart terbaru dipakai sebagai cart utama.
    Item dari cart lama akan digabungkan ke cart utama lalu cart lama dihapus.
    """
    if request.user.is_authenticated:
        carts = list(
            Cart.objects.filter(user=request.user).order_by("-updated_at", "-id")
        )
    else:
        session_id = request.session.session_key
        if not session_id:
            if not create:
                return None
            request.session.create()
            session_id = request.session.session_key

        carts = list(
            Cart.objects.filter(session_id=session_id, user=None).order_by(
                "-updated_at", "-id"
            )
        )

    if not carts:
        if not create:
            return None

        if request.user.is_authenticated:
            return Cart.objects.create(user=request.user)

        return Cart.objects.create(session_id=request.session.session_key, user=None)

    primary_cart = carts[0]

    if not consolidate or len(carts) == 1:
        return primary_cart

    with transaction.atomic():
        for old_cart in carts[1:]:
            for old_item in old_cart.items.select_related("product"):
                primary_item, created = CartItem.objects.get_or_create(
                    cart=primary_cart,
                    product=old_item.product,
                    defaults={"quantity": old_item.quantity},
                )
                if not created:
                    primary_item.quantity += old_item.quantity
                    primary_item.save(update_fields=["quantity"])
            old_cart.delete()

    return primary_cart
