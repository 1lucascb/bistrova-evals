"""Order operations backed by the application's in-memory state."""

from collections.abc import Iterable, Mapping

from bistrova.domain.menu import MENU
from bistrova.domain.models import MenuItem, Order, OrderItem, OrderStatus
from bistrova.state import ApplicationState, application_state


def get_current_order(
    customer_id: str,
    *,
    state: ApplicationState = application_state,
) -> Order | None:
    """Return the active order associated with a customer/session identifier."""
    return state.orders.get(customer_id)


def update_order(
    customer_id: str,
    items: Iterable[OrderItem | Mapping[str, object]],
    *,
    state: ApplicationState = application_state,
) -> Order:
    """Replace an order's contents, resolving names and prices from the menu.

    Each item must provide ``menu_item_id`` and a positive ``quantity``. Optional
    ``customizations`` are stored as customer-provided strings.
    """
    if not customer_id.strip():
        raise ValueError("customer_id must not be empty")

    current = state.orders.get(customer_id)
    if current is not None and current.status == OrderStatus.PAID:
        raise ValueError("A paid order cannot be changed")

    menu_by_id: dict[str, MenuItem] = {
        menu_item.id: menu_item
        for category_items in MENU.values()
        for menu_item in category_items
    }
    order_items: list[OrderItem] = []
    for requested in items:
        data = requested.model_dump() if isinstance(requested, OrderItem) else requested
        menu_item_id = str(data.get("menu_item_id", ""))
        menu_item = menu_by_id.get(menu_item_id)
        if menu_item is None:
            raise ValueError(f"Unknown menu item: {menu_item_id}")
        if not menu_item.available:
            raise ValueError(f"Menu item is unavailable: {menu_item.name}")

        quantity = int(data.get("quantity", 0))
        customizations = data.get("customizations", [])
        if isinstance(customizations, str):
            customizations = [customizations]
        order_items.append(
            OrderItem(
                menu_item_id=menu_item.id,
                name=menu_item.name,
                quantity=quantity,
                unit_price=menu_item.price,
                customizations=[str(value) for value in customizations],
            )
        )

    order = current or Order()
    order.items = order_items
    order.status = OrderStatus.PENDING
    state.payment_links.pop(order.id, None)
    state.orders[customer_id] = order
    return order
