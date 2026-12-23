from bistrova.domain.models import MenuCategory, MenuItem
from decimal import Decimal


MENU: dict[MenuCategory, list[MenuItem]] = {
    MenuCategory.DISHES: [
        MenuItem(
            id="dish_001",
            name="Classic Cheeseburger",
            description="Beef patty, cheddar cheese, lettuce, tomato, and house sauce.",
            category=MenuCategory.DISHES,
            price=Decimal("32.90"),
        ),
        MenuItem(
            id="dish_002",
            name="Chicken Parmesan",
            description="Breaded chicken breast with tomato sauce, mozzarella, and rice.",
            category=MenuCategory.DISHES,
            price=Decimal("39.90"),
        ),
    ],
    MenuCategory.DESSERTS: [
        MenuItem(
            id="dessert_001",
            name="Chocolate Brownie",
            description="Warm chocolate brownie served with vanilla ice cream.",
            category=MenuCategory.DESSERTS,
            price=Decimal("18.90"),
        ),
    ],
    MenuCategory.SALADS: [
        MenuItem(
            id="salad_001",
            name="Caesar Salad",
            description="Romaine lettuce, parmesan cheese, croutons, and Caesar dressing.",
            category=MenuCategory.SALADS,
            price=Decimal("24.90"),
        ),
    ],
    MenuCategory.DRINKS: [
        MenuItem(
            id="drink_001",
            name="Coca-Cola",
            description="Chilled Coca-Cola, 350ml.",
            category=MenuCategory.DRINKS,
            price=Decimal("6.90"),
        ),
        MenuItem(
            id="drink_002",
            name="Fresh Orange Juice",
            description="Freshly squeezed orange juice, 300ml.",
            category=MenuCategory.DRINKS,
            price=Decimal("10.90"),
        ),
    ],
}
