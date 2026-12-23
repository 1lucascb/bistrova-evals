from bistrova.services.menu_services import get_menu, list_items

def list_menu_items(category: str | None = None) -> str:
    """
    Retrieve restaurant menu items, including their names, descriptions, prices,
    and availability.

    Use this tool whenever a customer asks about the menu, available dishes,
    specific food categories, prices, ingredients, or item availability.

    Args:
        category: Optional menu category to filter by.
            Supported categories: dishes, desserts, salads, drinks.
            If omitted, returns items from all categories.

    Returns:
        A formatted list of available menu items containing their name, description,
        price, and availability. Returns an informative message if no items
        match the requested category.
    """
    items = list_items(category=category, available_only=True)

    if not items:
        return f"No menu items found for category: {category}."

    return "\n".join(
        f"- Id: {item.id} | {item.name} | {item.description} | "
        f"Price: R${item.price:.2f} | "
        f"Available: {'Yes' if item.available else 'No'}"
        for item in items
    )