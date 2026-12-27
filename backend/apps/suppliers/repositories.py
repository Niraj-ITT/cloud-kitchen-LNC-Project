from apps.suppliers.models import PurchaseOrder, PurchaseOrderItem, Supplier


def list_suppliers():
    return Supplier.objects.all()


def find_supplier(supplier_id: int):
    return Supplier.objects.filter(pk=supplier_id).first()


def create_purchase_order(supplier: Supplier, status: str) -> PurchaseOrder:
    return PurchaseOrder.objects.create(supplier=supplier, status=status)


def create_purchase_order_item(
    po: PurchaseOrder, ingredient, quantity_ordered
) -> PurchaseOrderItem:
    return PurchaseOrderItem.objects.create(
        purchase_order=po,
        ingredient=ingredient,
        quantity_ordered=quantity_ordered,
    )


def find_purchase_order(po_id: int):
    return (
        PurchaseOrder.objects.select_related("supplier")
        .prefetch_related("items", "items__ingredient")
        .filter(pk=po_id)
        .first()
    )


def list_purchase_orders():
    return (
        PurchaseOrder.objects.select_related("supplier")
        .prefetch_related("items", "items__ingredient")
        .all()
    )


def save_purchase_order(po: PurchaseOrder) -> PurchaseOrder:
    po.save()
    return po
