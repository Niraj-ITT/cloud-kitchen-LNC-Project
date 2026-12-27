import { useEffect, useState } from "react";
import { request } from "../api/client.js";
import { formatMoney } from "../utils/money.js";

export function MenuPage({ onAddToCart }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    request("/api/menu-items", { token: null })
      .then((data) => setItems(data))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <p>Loading menu...</p>;
  if (error) return <p className="error">{error}</p>;
  if (items.length === 0) return <p>No menu items available yet.</p>;

  return (
    <div>
      <h2>Menu</h2>
      <div className="grid">
        {items.map((item) => {
          const orderable = item.is_available && item.is_orderable;
          return (
            <div key={item.id} className="card">
              <h3>{item.name}</h3>
              <p>
                <span className="badge">{item.category_name}</span>{" "}
                <span className={`badge ${item.is_veg ? "badge-success" : "badge-danger"}`}>
                  {item.is_veg ? "VEG" : "NON-VEG"}
                </span>{" "}
                {!orderable && <span className="badge badge-danger">SOLD OUT</span>}
              </p>
              <p>
                <strong>{formatMoney(item.price)}</strong> · {item.prep_time_min} min
              </p>
              <button type="button" disabled={!orderable} onClick={() => onAddToCart(item)}>
                {orderable ? "Add to Cart" : "Unavailable"}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
