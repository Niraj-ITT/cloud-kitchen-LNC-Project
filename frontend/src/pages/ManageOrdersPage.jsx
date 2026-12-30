import { useCallback, useEffect, useState } from "react";
import { request } from "../api/client.js";
import { formatMoney } from "../utils/money.js";

export function ManageOrdersPage() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOrders = useCallback(async () => {
    setError("");
    try {
      setOrders(await request("/api/orders"));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  async function runAction(path, method = "POST", body) {
    setError("");
    try {
      await request(path, { method, body });
      await loadOrders();
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) return <p>Loading orders...</p>;

  return (
    <div>
      <h2>Manage Orders</h2>
      {error && <p className="error">{error}</p>}
      {orders.length === 0 ? (
        <p>No orders found.</p>
      ) : (
        orders.map((order) => {
          const canCancel = order.status === "PLACED" || order.status === "CONFIRMED";
          const canAssign = order.status === "READY" && order.order_type === "DELIVERY";
          const canCompletePickup = order.status === "READY" && order.order_type === "PICKUP";
          const canRefund =
            order.payment_status === "PAID" &&
            (order.status === "DELIVERY_FAILED" || order.status === "CANCELLED");
          return (
            <div key={order.id} className="card">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <div>
                  <strong>Order #{order.id}</strong> ({order.customer_name}) ·{" "}
                  <span className="badge">{order.order_type}</span>{" "}
                  <span className="badge badge-warning">{order.status}</span>{" "}
                  <span className="badge">{order.payment_status}</span>
                </div>
                <strong>{formatMoney(order.total)}</strong>
              </div>
              <div className="row" style={{ marginTop: "0.75rem" }}>
                {canAssign && (
                  <button
                    type="button"
                    onClick={() => runAction(`/api/orders/${order.id}/assign-delivery`)}
                  >
                    Assign Partner
                  </button>
                )}
                {canCompletePickup && (
                  <button
                    type="button"
                    onClick={() =>
                      runAction(`/api/orders/${order.id}/status`, "PATCH", {
                        status: "COMPLETED",
                      })
                    }
                  >
                    Mark Completed
                  </button>
                )}
                {canRefund && (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() =>
                      runAction(`/api/orders/${order.id}/refund`, "POST", {
                        reason: "Manager refund",
                      })
                    }
                  >
                    Refund Full
                  </button>
                )}
                {canCancel && (
                  <button
                    type="button"
                    className="btn-danger"
                    onClick={() => runAction(`/api/orders/${order.id}/cancel`)}
                  >
                    Cancel
                  </button>
                )}
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
