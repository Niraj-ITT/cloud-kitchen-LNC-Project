import { useEffect, useState } from "react";
import { request } from "../api/client.js";
import { formatMoney } from "../utils/money.js";
import { formatRecordRows } from "../utils/staffHelpers.js";

export function ReportsPage() {
  const [sales, setSales] = useState(null);
  const [peakHours, setPeakHours] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([request("/api/reports/sales"), request("/api/reports/peak-hours")])
      .then(([salesData, hoursData]) => {
        setSales(salesData);
        setPeakHours(hoursData);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p>Loading reports...</p>;
  if (error) return <p className="error">{error}</p>;
  if (!sales) return <p>No report data available.</p>;

  const paymentRows = formatRecordRows(sales.by_payment_mode);
  const categoryRows = formatRecordRows(sales.by_category);

  return (
    <div>
      <h2>Reports</h2>
      <div className="card">
        <h3>Sales Summary</h3>
        <p>
          Total Confirmed Orders: <strong>{sales.total_orders}</strong> · Total Revenue:{" "}
          <strong>{formatMoney(sales.total_revenue)}</strong>
        </p>
      </div>

      <div className="card">
        <h3>Revenue by Payment Mode</h3>
        <table>
          <thead>
            <tr>
              <th>Mode</th>
              <th>Revenue</th>
            </tr>
          </thead>
          <tbody>
            {paymentRows.map((row) => (
              <tr key={row.label}>
                <td>{row.label}</td>
                <td>{formatMoney(row.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Revenue by Category</h3>
        <table>
          <thead>
            <tr>
              <th>Category</th>
              <th>Revenue</th>
            </tr>
          </thead>
          <tbody>
            {categoryRows.map((row) => (
              <tr key={row.label}>
                <td>{row.label}</td>
                <td>{formatMoney(row.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h3>Peak Hours</h3>
        {peakHours.length === 0 ? (
          <p>No order hours recorded yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Hour (IST)</th>
                <th>Orders</th>
              </tr>
            </thead>
            <tbody>
              {peakHours.map((entry) => (
                <tr key={entry.hour}>
                  <td>{entry.hour}:00</td>
                  <td>{entry.order_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
