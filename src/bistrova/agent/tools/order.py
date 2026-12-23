
"""Order management tools exposed to the restaurant assistant."""

from bistrova.services.order_services import (
    get_current_order as fetch_order,
    update_order,
)
from bistrova.services.payment_services import (
    create_payment_link as generate_payment_link,
)
from bistrova.services.handoff_services import human_handoff


def _format_order(order) -> str:
    """Format an order into a customer-readable summary."""
    if not order.items:
        return f"Order {order.id} is currently empty."

    lines = [
        f"Order ID: {order.id}",
        f"Status: {order.status.value}",
        "Items:",
    ]

    for item in order.items:
        lines.append(
            f"- {item.quantity}x {item.name} "
            f"({item.unit_price:.2f} each) "
            f"= {item.subtotal:.2f}"
        )

        if item.customizations:
            lines.append(
                f"  Customizations: {', '.join(item.customizations)}"
            )

    lines.append(f"Total: R${order.total:.2f}")

    return "\n".join(lines)


def get_current_order(customer_id: str) -> str:
    """
    Retrieve the customer's current restaurant order.

    Use this tool whenever the customer asks to see their order,
    check its contents, review quantities, or confirm the current total.

    Args:
        customer_id: Identifier of the customer whose order should be retrieved.

    Returns:
        The order ID, status, items, quantities, customizations, and total price.
        Returns an informative message when no order exists.
    """
    order = fetch_order(customer_id)

    if order is None:
        return "The customer does not have an active order."

    return _format_order(order)


def add_order_item(
    customer_id: str,
    menu_item_id: str,
    quantity: int,
    customizations: list[str] | None = None,
) -> str:
    """
    Add a menu item to the customer's current order.

    Use this tool whenever the customer wants to add a dish, dessert,
    salad, or drink to their order.

    The tool automatically preserves existing order items and resolves
    the item's name and price from the restaurant menu.

    Args:
        customer_id: Identifier of the customer.
        menu_item_id: Exact identifier of the menu item.
        quantity: Number of units to add. Must be a positive integer.
        customizations: Optional list of customer-requested customizations.

    Returns:
        The updated order summary, including its new total.
    """
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    current = fetch_order(customer_id)

    items = (
        [
            item.model_dump(
                include={"menu_item_id", "quantity", "customizations"}
            )
            for item in current.items
        ]
        if current is not None
        else []
    )

    items.append(
        {
            "menu_item_id": menu_item_id,
            "quantity": quantity,
            "customizations": customizations or [],
        }
    )

    updated = update_order(customer_id, items)

    return f"Item added successfully.\n\n{_format_order(updated)}"


def remove_order_item(
    customer_id: str,
    menu_item_id: str,
) -> str:
    """
    Remove a menu item from the customer's current order.

    Use this tool whenever the customer asks to remove or cancel
    an item from their order.

    All order lines matching the provided menu item ID are removed.

    Args:
        customer_id: Identifier of the customer.
        menu_item_id: Identifier of the menu item to remove.

    Returns:
        The updated order summary, including its new total.
    """
    current = fetch_order(customer_id)

    if current is None:
        return "The customer does not have an active order."

    remaining_items = [
        item.model_dump(
            include={"menu_item_id", "quantity", "customizations"}
        )
        for item in current.items
        if item.menu_item_id != menu_item_id
    ]

    if len(remaining_items) == len(current.items):
        return "The specified item was not found in the current order."

    updated = update_order(customer_id, remaining_items)

    return f"Item removed successfully.\n\n{_format_order(updated)}"


def create_payment_link(customer_id: str) -> str:
    """
    Generate a checkout link for the customer's current order.

    Use this tool when the customer has finished reviewing their order
    and explicitly wants to proceed with payment.

    The order must contain at least one item and must not have been paid.

    Args:
        customer_id: Identifier of the customer.

    Returns:
        The payment checkout URL and the amount to be paid.

    Important:
        Generating a payment link does not confirm payment.
        Payment must be independently verified.
    """
    checkout_url = generate_payment_link(customer_id)

    return (
        "Payment checkout created successfully.\n"
        f"Checkout URL: {checkout_url}"
    )


def request_human_handoff(
    customer_id: str,
    reason: str,
) -> str:
    """
    Request assistance from a human restaurant representative.

    Use this tool when the customer explicitly requests human assistance
    or when their request requires intervention beyond the agent's
    available capabilities.

    Args:
        customer_id: Identifier of the customer.
        reason: Brief explanation of why human assistance is required.

    Returns:
        Confirmation containing the handoff request identifier and status.
    """
    request = human_handoff(customer_id, reason)

    return (
        "Human assistance requested successfully.\n"
        f"Request ID: {request['id']}\n"
        f"Status: {request['status']}"
    )
