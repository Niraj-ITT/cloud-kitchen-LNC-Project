from django.db import transaction

from apps.audit.services import record_audit
from apps.common.clock import SystemClock
from apps.common.errors import NotFoundError, ValidationFailedError
from apps.inventory.services import create_batch, get_ingredient
from apps.suppliers import repositories
from apps.suppliers.domain.state_machine import check_po_transition
from apps.suppliers.models import PurchaseOrder


def list_purchase_orders():
    return repositories.list_purchase_orders()


def get_purchase_order(po_id: int) -> PurchaseOrder:
    po = repositories.find_purchase_order(po_id)
    if po is None:
        raise NotFoundError(f"Purchase order {po_id} not found.")
    return po


def create_purchase_order(actor, supplier_id: int, items: list[dict]) -> PurchaseOrder:
    if not items:
        raise ValidationFailedError("Purchase order must contain at least one item.")
    supplier = repositories.find_supplier(supplier_id)
    if supplier is None:
        raise NotFoundError(f"Supplier {supplier_id} not found.")

    with transaction.atomic():
        po = repositories.create_purchase_order(supplier, status=PurchaseOrder.Status.SENT)
        for entry in items:
            ingredient = get_ingredient(entry["ingredient_id"])
            repositories.create_purchase_order_item(po, ingredient, entry["quantity_ordered"])
    record_audit(
        actor,
        "PO_STATUS_CHANGED",
        f"purchase_order:{po.id}",
        None,
        {"status": po.status},
    )
    return repositories.find_purchase_order(po.id)


def receive_purchase_order(
    actor, po_id: int, received_items: list[dict], clock=None
) -> PurchaseOrder:
    if not received_items:
        raise ValidationFailedError("Provide at least one item to receive.")
    po = get_purchase_order(po_id)
    item_map = {item.id: item for item in po.items.all()}
    now = (clock or SystemClock()).now()

    with transaction.atomic():
        for entry in received_items:
            po_item = item_map.get(entry["item_id"])
            if po_item is None:
                raise NotFoundError(
                    f"Purchase order item {entry['item_id']} not found on PO #{po.id}."
                )
            qty = entry["quantity_received"]
            if qty <= 0:
                raise ValidationFailedError("Received quantity must be positive.")
            if po_item.quantity_received + qty > po_item.quantity_ordered:
                raise ValidationFailedError(
                    f"Cannot receive {qty} for '{po_item.ingredient.name}'; "
                    f"ordered {po_item.quantity_ordered}, already received "
                    f"{po_item.quantity_received}."
                )
            po_item.quantity_received += qty
            po_item.unit_cost = entry["unit_cost"]
            po_item.save(update_fields=["quantity_received", "unit_cost"])
            create_batch(
                {
                    "ingredient": po_item.ingredient,
                    "quantity_remaining": qty,
                    "unit_cost": entry["unit_cost"],
                    "expiry_date": entry["expiry_date"],
                }
            )

        all_received = all(i.quantity_received >= i.quantity_ordered for i in po.items.all())
        new_status = (
            PurchaseOrder.Status.RECEIVED
            if all_received
            else PurchaseOrder.Status.PARTIALLY_RECEIVED
        )
        old_status = po.status
        check_po_transition(old_status, new_status)
        po.status = new_status
        po.received_at = now
        repositories.save_purchase_order(po)
        record_audit(
            actor,
            "PO_STATUS_CHANGED",
            f"purchase_order:{po.id}",
            {"status": old_status},
            {"status": new_status},
        )
    return repositories.find_purchase_order(po.id)
