from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrOwner
from apps.reports import services


class SalesReportView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request):
        return Response(services.get_sales_report())


class PeakHoursReportView(APIView):
    permission_classes = [IsManagerOrOwner]

    def get(self, request):
        return Response(services.get_peak_hours_report())
