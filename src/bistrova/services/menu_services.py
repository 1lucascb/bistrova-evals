"""Read-only menu lookup services."""

from bistrova.domain.menu import MENU
from bistrova.domain.models import MenuCategory, MenuItem


def get_menu() -> dict[MenuCategory, list[MenuItem]]:
    """Return the complete menu, including items marked unavailable."""
    return {category: list(items) for category, items in MENU.items()}


def list_items(
    category: MenuCategory | str | None = None,
    *,
    available_only: bool = True,
) -> list[MenuItem]:
    """List menu items, optionally filtered by category and availability."""
    selected_category = MenuCategory(category) if category is not None else None
    items = (
        MENU[selected_category]
        if selected_category is not None
        else [item for category_items in MENU.values() for item in category_items]
    )
    return [item for item in items if item.available or not available_only]
