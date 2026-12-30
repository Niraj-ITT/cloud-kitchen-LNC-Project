import { useCallback, useEffect, useState } from "react";
import { request } from "../api/client.js";

export function InventoryPage() {
  const [ingredients, setIngredients] = useState([]);
  const [batches, setBatches] = useState([]);
  const [batchId, setBatchId] = useState("");
  const [quantity, setQuantity] = useState("1.000");
  const [reason, setReason] = useState("SPILLED");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadInventory = useCallback(async () => {
    setError("");
    try {
      const [ingData, batchData] = await Promise.all([
        request("/api/inventory/ingredients"),
        request("/api/inventory/batches"),
      ]);
      setIngredients(ingData);
      setBatches(batchData);
      if (batchData.length > 0 && !batchId) {
        setBatchId(String(batchData[0].id));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [batchId]);

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  async function handleWastage(event) {
    event.preventDefault();
    setError("");
    try {
      await request("/api/inventory/wastage", {
        method: "POST",
        body: { batch_id: Number(batchId), quantity, reason },
      });
      await loadInventory();
    } catch (err) {
      setError(err.message);
    }
  }

  if (loading) return <p>Loading inventory...</p>;

  return (
    <div>
      <h2>Inventory</h2>
      {error && <p className="error">{error}</p>}
      <div className="card">
        <h3>Stock Levels</h3>
        {ingredients.length === 0 ? (
          <p>No ingredients found.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Ingredient</th>
                <th>Total Stock</th>
                <th>Reorder Level</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {ingredients.map((ing) => {
                const isLow = Number(ing.total_stock) <= Number(ing.reorder_level);
                return (
                  <tr key={ing.id}>
                    <td>{ing.name}</td>
                    <td>
                      {ing.total_stock} {ing.unit}
                    </td>
                    <td>
                      {ing.reorder_level} {ing.unit}
                    </td>
                    <td>
                      {isLow ? (
                        <span className="badge badge-danger">LOW STOCK</span>
                      ) : (
                        <span className="badge badge-success">OK</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      <div className="card">
        <h3>Log Wastage</h3>
        <form onSubmit={handleWastage} className="row">
          <select value={batchId} onChange={(e) => setBatchId(e.target.value)}>
            {batches.map((b) => (
              <option key={b.id} value={b.id}>
                Batch #{b.id} - {b.ingredient_name} ({b.quantity_remaining} left, exp{" "}
                {b.expiry_date})
              </option>
            ))}
          </select>
          <input
            style={{ width: "120px" }}
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            required
          />
          <select value={reason} onChange={(e) => setReason(e.target.value)}>
            <option value="EXPIRED">EXPIRED</option>
            <option value="SPILLED">SPILLED</option>
            <option value="MISTAKE">MISTAKE</option>
          </select>
          <button type="submit" className="btn-danger">
            Log Wastage
          </button>
        </form>
      </div>
    </div>
  );
}
