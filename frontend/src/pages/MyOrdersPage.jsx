import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { request } from "../api/client.js";
import { formatMoney } from "../utils/money.js";

export function MyOrdersPage() {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    request("/api/orders")
      .then((data) => setOrders(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p>Loading orders...</p>;
  if (error) return <p className="error">{error}</p>;
  if (orders.length === 0) return <p>You have not placed any orders yet.</p>;

  return (
    <div>
      <h2>My Orders</h2>
      {orders.map((order) => (
        <div key={order.id} className="card">
          <div className="row" style={{ justifyContent: "space-between" }}>
            <div>
              <strong>Order #{order.id}</strong> · <span className="badge">{order.status}</span> ·{" "}
              <span className="badge badge-warning">{order.payment_status}</span>
            </div>
            <div>
              <strong>{formatMoney(order.total)}</strong>{" "}
              <Link to={`/orders/${order.id}`}>View</Link>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
