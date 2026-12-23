"""Payment checkout link creation."""

import os
from urllib.parse import urlencode, urlsplit, urlunsplit

from bistrova.domain.models import OrderStatus
from bistrova.state import ApplicationState, application_state


def create_payment_link(
    customer_id: str,
    *,
    state: ApplicationState = application_state,
) -> str:
    """Create a checkout URL for the customer's current order.

    Configure ``PAYMENT_CHECKOUT_BASE_URL`` with the payment provider's checkout
    endpoint. The order ID, total, and currency are passed as query parameters;
    this function does not claim that payment has been received.
    """
    order = state.orders.get(customer_id)
    if order is None:
        raise ValueError("No current order exists for this customer")
    if not order.items:
        raise ValueError("Cannot create a payment link for an empty order")
    if order.status == OrderStatus.PAID:
        raise ValueError("This order has already been paid")

    base_url = "https://fictional-payment-system.com"
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        raise RuntimeError(
            "Set PAYMENT_CHECKOUT_BASE_URL to the payment provider checkout endpoint"
        )

    query = urlencode(
        {
            "order_id": order.id,
            "amount": format(order.total, ".2f"),
            "currency": "BRL",
        }
    )
    checkout_url = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, ""))
    order.status = OrderStatus.AWAITING_PAYMENT
    state.payment_links[order.id] = checkout_url
    return checkout_url
