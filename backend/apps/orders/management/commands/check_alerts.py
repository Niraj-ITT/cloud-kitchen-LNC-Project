from django.core.management.base import BaseCommand

from apps.delivery.services import check_unassigned_delivery_alerts
from apps.inventory.services import check_expiry_alerts
from apps.orders.services import check_kitchen_alerts


class Command(BaseCommand):
    help = "Check time-based operational alerts and publish notifications."

    def handle(self, *args, **options):
        check_kitchen_alerts()
        check_unassigned_delivery_alerts()
        check_expiry_alerts()
        self.stdout.write("Operational alert checks completed.")
