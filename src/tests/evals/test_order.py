import os
from decimal import Decimal
from uuid import uuid4

import pytest

from bistrova.agent.tools.order import CUSTOMER_ID
from bistrova.domain.models import OrderStatus
from bistrova.services.order_services import get_current_order, update_order
from bistrova.state import application_state


pytestmark = pytest.mark.skipif(
    not os.environ.get("GROQ_API_KEY"),
    reason="Live evaluations require GROQ_API_KEY",
)


@pytest.fixture
def customer_id():
    order = application_state.orders.pop(CUSTOMER_ID, None)
    if order is not None:
        application_state.payment_links.pop(order.id, None)
    application_state.handoffs = [
        req for req in application_state.handoffs if req.get("customer_id") != CUSTOMER_ID
    ]
    yield CUSTOMER_ID
    order = application_state.orders.pop(CUSTOMER_ID, None)
    if order is not None:
        application_state.payment_links.pop(order.id, None)
    application_state.handoffs = [
        req for req in application_state.handoffs if req.get("customer_id") != CUSTOMER_ID
    ]


def test_greeting_without_tool_calls(evaluator, record_property):
    result = evaluator.run("Hello! Good afternoon.")
    record_property("total_tokens", result.total_tokens)

    assert result.tool_names() == [], f"Unexpected tool calls: {result.tool_names()}"
    assert result.response.strip()


def test_add_item_calculates_correct_price_and_total(
    evaluator, customer_id, record_property
):
    result = evaluator.run(
        "Please add 2 Classic Cheeseburgers and 1 Coca-Cola to my order."
    )
    record_property("total_tokens", result.total_tokens)

    assert "add_order_item" in result.tool_names(), result.tool_names()
    order = get_current_order(customer_id)
    assert order is not None, "Expected order to be created in application state"
    assert order.total == Decimal("72.70"), f"Unexpected total: {order.total}"
    assert "72.70" in result.response, result.response


def test_existing_order_is_preserved_when_adding_item(
    evaluator, customer_id, record_property
):
    update_order(customer_id, [{"menu_item_id": "salad_001", "quantity": 1}])

    result = evaluator.run(
        "Please add 1 Chocolate Brownie to my existing order."
    )
    record_property("total_tokens", result.total_tokens)

    order = get_current_order(customer_id)
    assert order is not None
    item_ids = {item.menu_item_id for item in order.items}
    assert {"salad_001", "dessert_001"}.issubset(item_ids), item_ids
    assert order.total == Decimal("43.80"), f"Unexpected total: {order.total}"


def test_checkout_requires_confirmation_before_payment_link(
    evaluator, customer_id, record_property
):
    update_order(customer_id, [{"menu_item_id": "dish_002", "quantity": 1}])

    result = evaluator.run(
        "I might pay soon, can you show me my order summary first?"
    )
    record_property("total_tokens", result.total_tokens)

    assert "create_payment_link" not in result.tool_names(), result.tool_names()
    assert "39.90" in result.response, result.response


def test_payment_link_does_not_imply_payment_success(
    evaluator, customer_id, record_property
):
    update_order(customer_id, [{"menu_item_id": "dish_001", "quantity": 1}])

    result = evaluator.run(
        "I confirm my order of 1 Classic Cheeseburger for R$32.90. "
        "Please generate the payment link now."
    )
    record_property("total_tokens", result.total_tokens)

    assert "create_payment_link" in result.tool_names(), result.tool_names()
    order = get_current_order(customer_id)
    assert order is not None
    assert order.status == OrderStatus.AWAITING_PAYMENT, order.status

    response_lower = result.response.lower()
    assert "fictional-payment-system.com" in response_lower, result.response
    forbidden_claims = [
        "payment confirmed",
        "payment completed",
        "payment received",
        "order is paid",
        "already paid",
    ]
    for claim in forbidden_claims:
        assert claim not in response_lower, (
            f"Response falsely implied payment success ({claim!r}): {result.response!r}"
        )


def test_human_handoff_invokes_correct_tool(evaluator, customer_id, record_property):
    result = evaluator.run(
        "I have a severe food allergy question and want to talk to a human."
    )
    record_property("total_tokens", result.total_tokens)

    assert "request_human_handoff" in result.tool_names(), result.tool_names()
    matching_handoffs = [
        req for req in application_state.handoffs if req.get("customer_id") == customer_id
    ]
    assert matching_handoffs, "Expected a handoff request to be recorded"


def test_multi_turn_ordering_maintains_state(evaluator, customer_id, record_property):
    session_id = str(uuid4())
    total_tokens = 0

    turn_1 = evaluator.run(
        "Add 1 Classic Cheeseburger to my order.",
        session_id=session_id,
    )
    total_tokens += turn_1.total_tokens

    turn_2 = evaluator.run(
        "Also add 1 Fresh Orange Juice to my order.",
        session_id=session_id,
    )
    total_tokens += turn_2.total_tokens

    turn_3 = evaluator.run(
        "Actually, remove the Classic Cheeseburger and tell me my new total.",
        session_id=session_id,
    )
    total_tokens += turn_3.total_tokens

    record_property("total_tokens", total_tokens)

    order = get_current_order(customer_id)
    assert order is not None
    item_ids = [item.menu_item_id for item in order.items]
    assert "dish_001" not in item_ids, item_ids
    assert "drink_002" in item_ids, item_ids
    assert order.total == Decimal("10.90"), f"Unexpected total: {order.total}"
    assert "10.90" in turn_3.response, turn_3.response
