
from decimal import Decimal
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class MenuCategory(StrEnum):
    DISHES = "dishes"
    DESSERTS = "desserts"
    SALADS = "salads"
    DRINKS = "drinks"


class OrderStatus(StrEnum):
    PENDING = "pending"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"


class MenuItem(BaseModel):
    id: str
    name: str
    description: str
    category: MenuCategory
    price: Decimal = Field(gt=0)
    available: bool = True


class OrderItem(BaseModel):
    menu_item_id: str
    name: str
    quantity: int = Field(gt=0)
    unit_price: Decimal = Field(gt=0)
    customizations: list[str] = Field(default_factory=list)

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity


class Order(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    items: list[OrderItem] = Field(default_factory=list)
    status: OrderStatus = OrderStatus.PENDING

    @property
    def total(self) -> Decimal:
        return sum(
            (item.subtotal for item in self.items),
            start=Decimal("0.00"),
        )
