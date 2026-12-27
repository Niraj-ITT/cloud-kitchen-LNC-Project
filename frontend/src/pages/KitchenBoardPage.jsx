import { useCallback, useEffect, useState } from "react";
import { request } from "../api/client.js";
import { getNextKitchenStatus } from "../utils/staffHelpers.js";

export function KitchenBoardPage() {
  const [queue, setQueue] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadQueue = useCallback(async () => {
    setError("");
    try {
      setQueue(await request("/api/kitchen/queue"));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  async function advanceOrder(orderId, nextStatus) {
    setError("");
    try {
      await request(`/api/orders/${orderId}/status`, {
        method: "PATCH",
        body: { status: nextStatus },
      });
      await loadQueue();
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) return <p>Loading kitchen queue...</p>;

  return (
    <div>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h2>Kitchen Board</h2>
        <button type="button" className="btn-secondary" onClick={loadQueue}>
          Refresh
        </button>
      </div>
      {error && <p className="error">{error}</p>}
      {queue.length === 0 ? (
        <p>No active orders in the kitchen queue.</p>
      ) : (
        <div className="grid">
          {queue.map((order) => {
            const nextStatus = getNextKitchenStatus(order.status);
            return (
              <div key={order.id} className="card">
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <strong>Order #{order.id}</strong>
                  {order.is_delayed && <span className="badge badge-danger">DELAYED</span>}
                </div>
                <p>
                  <span className="badge">{order.order_type}</span>{" "}
                  <span className="badge badge-warning">{order.status}</span>
                </p>
                <p className="muted" style={{ color: "#52606d" }}>
                  Waiting: {order.waiting_minutes} min (est. {order.max_prep_time_min} min)
                </p>
                <ul>
                  {order.items.map((item) => (
                    <li key={item.menu_item}>
                      {item.quantity}x {item.name}
                    </li>
                  ))}
                </ul>
                {nextStatus && (
                  <button type="button" onClick={() => advanceOrder(order.id, nextStatus)}>
                    Mark {nextStatus}
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
