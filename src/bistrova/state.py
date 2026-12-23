"""In-memory state shared by the application services."""

from bistrova.domain.models import Order


class ApplicationState:
    def __init__(self) -> None:
        # Orders are keyed by the customer/session identifier supplied by the caller.
        self.orders: dict[str, Order] = {}
        self.payment_links: dict[str, str] = {}
        self.handoffs: list[dict[str, str]] = []


application_state = ApplicationState()
