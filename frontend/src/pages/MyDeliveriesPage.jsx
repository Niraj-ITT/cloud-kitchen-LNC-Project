import { useCallback, useEffect, useState } from "react";
import { request } from "../api/client.js";
import { formatMoney } from "../utils/money.js";

export function MyDeliveriesPage() {
  const [deliveries, setDeliveries] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [failureReason, setFailureReason] = useState("Customer unreachable");

  const loadDeliveries = useCallback(async () => {
    setError("");
    try {
      setDeliveries(await request("/api/deliveries/mine"));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDeliveries();
  }, [loadDeliveries]);

  async function updateStatus(deliveryId, body) {
    setError("");
    try {
      await request(`/api/deliveries/${deliveryId}/status`, { method: "PATCH", body });
      await loadDeliveries();
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) return <p>Loading deliveries...</p>;

  return (
    <div>
      <h2>My Deliveries</h2>
      {error && <p className="error">{error}</p>}
      {deliveries.length === 0 ? (
        <p>No deliveries assigned right now.</p>
      ) : (
        deliveries.map((d) => (
          <div key={d.id} className="card">
            <p>
              <strong>Order #{d.order_id}</strong> · <span className="badge">{d.status}</span> ·{" "}
              {d.payment_mode} ({formatMoney(d.total)})
            </p>
            <p>
              Customer: {d.customer_first_name}
              {d.customer_phone ? ` · Phone: ${d.customer_phone}` : " (phone hidden until pickup)"}
            </p>
            <p>Address: {d.address_text}</p>
            <div className="row">
              {d.status === "ASSIGNED" && (
                <button type="button" onClick={() => updateStatus(d.id, { status: "PICKED_UP" })}>
                  Mark Picked Up
                </button>
              )}
              {d.status === "PICKED_UP" && (
                <>
                  <button
                    type="button"
                    onClick={() =>
                      updateStatus(d.id, {
                        status: "DELIVERED",
                        cash_collected: d.payment_mode === "COD",
                      })
                    }
                  >
                    {d.payment_mode === "COD"
                      ? "Mark Delivered (Cash Collected)"
                      : "Mark Delivered"}
                  </button>
                  <input
                    style={{ width: "220px" }}
                    value={failureReason}
                    onChange={(e) => setFailureReason(e.target.value)}
                    placeholder="Failure reason"
                  />
                  <button
                    type="button"
                    className="btn-danger"
                    onClick={() =>
                      updateStatus(d.id, { status: "FAILED", failure_reason: failureReason })
                    }
                  >
                    Mark Failed
                  </button>
                </>
              )}
            </div>
          </div>
        ))
      )}
    </div>
  );
}
