from django.core.management.base import BaseCommand

from apps.payments.services import expire_unpaid_orders


class Command(BaseCommand):
    help = "Cancel PLACED online orders that exceeded the payment timeout."

    def handle(self, *args, **options):
        count = expire_unpaid_orders()
        self.stdout.write(f"Cancelled {count} unpaid order(s).")
