from django import template

register = template.Library()


@register.inclusion_tag("storefront/layouts/komponen/_category_icon.html")
def category_icon(icon_key, size="default"):
    """
    Render SVG icon for a category based on its icon_key.

    Usage:
        {% category_icon "food" %}
        {% category_icon category.icon_key "sm" %}
    """
    return {"icon_key": icon_key, "size": size}
