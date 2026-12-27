from django.core.management.base import BaseCommand

from apps.orders.services import check_kitchen_alerts


class Command(BaseCommand):
    help = "Check time-based operational alerts and publish notifications."

    def handle(self, *args, **options):
        check_kitchen_alerts()
        self.stdout.write("Operational alert checks completed.")
