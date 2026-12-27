from django.urls import path

from apps.reports.views import PeakHoursReportView, SalesReportView

urlpatterns = [
    path("reports/sales", SalesReportView.as_view(), name="reports-sales"),
    path("reports/peak-hours", PeakHoursReportView.as_view(), name="reports-peak-hours"),
]
