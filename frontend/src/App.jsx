import { useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext.jsx";
import { NavBar } from "./components/NavBar.jsx";
import { ProtectedRoute } from "./components/ProtectedRoute.jsx";
import { CheckoutPage } from "./pages/CheckoutPage.jsx";
import { InventoryPage } from "./pages/InventoryPage.jsx";
import { KitchenBoardPage } from "./pages/KitchenBoardPage.jsx";
import { LoginPage } from "./pages/LoginPage.jsx";
import { ManageOrdersPage } from "./pages/ManageOrdersPage.jsx";
import { MenuPage } from "./pages/MenuPage.jsx";
import { MyDeliveriesPage } from "./pages/MyDeliveriesPage.jsx";
import { MyOrdersPage } from "./pages/MyOrdersPage.jsx";
import { OrderDetailPage } from "./pages/OrderDetailPage.jsx";
import { RegisterPage } from "./pages/RegisterPage.jsx";
import { ReportsPage } from "./pages/ReportsPage.jsx";

export function App() {
  const [cart, setCart] = useState([]);

  function handleAddToCart(item) {
    setCart((prev) => {
      const existing = prev.find((c) => c.id === item.id);
      if (existing) {
        return prev.map((c) => (c.id === item.id ? { ...c, quantity: c.quantity + 1 } : c));
      }
      return [...prev, { id: item.id, name: item.name, price: item.price, quantity: 1 }];
    });
  }

  function handleUpdateQty(id, quantity) {
    if (quantity <= 0) {
      setCart((prev) => prev.filter((c) => c.id !== id));
      return;
    }
    setCart((prev) => prev.map((c) => (c.id === id ? { ...c, quantity } : c)));
  }

  const cartCount = cart.reduce((sum, item) => sum + item.quantity, 0);

  return (
    <AuthProvider>
      <BrowserRouter>
        <NavBar cartCount={cartCount} />
        <main className="container">
          <Routes>
            <Route path="/" element={<MenuPage onAddToCart={handleAddToCart} />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/checkout"
              element={
                <ProtectedRoute allowedRoles={["CUSTOMER"]}>
                  <CheckoutPage
                    cart={cart}
                    onUpdateQty={handleUpdateQty}
                    onClearCart={() => setCart([])}
                  />
                </ProtectedRoute>
              }
            />
            <Route
              path="/orders"
              element={
                <ProtectedRoute allowedRoles={["CUSTOMER"]}>
                  <MyOrdersPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/orders/:id"
              element={
                <ProtectedRoute allowedRoles={["CUSTOMER", "OWNER", "MANAGER"]}>
                  <OrderDetailPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/kitchen"
              element={
                <ProtectedRoute allowedRoles={["KITCHEN_STAFF", "MANAGER", "OWNER"]}>
                  <KitchenBoardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/manage/orders"
              element={
                <ProtectedRoute allowedRoles={["MANAGER", "OWNER"]}>
                  <ManageOrdersPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/deliveries"
              element={
                <ProtectedRoute allowedRoles={["DELIVERY_PARTNER"]}>
                  <MyDeliveriesPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/inventory"
              element={
                <ProtectedRoute allowedRoles={["MANAGER", "OWNER"]}>
                  <InventoryPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/reports"
              element={
                <ProtectedRoute allowedRoles={["MANAGER", "OWNER"]}>
                  <ReportsPage />
                </ProtectedRoute>
              }
            />
          </Routes>
        </main>
      </BrowserRouter>
    </AuthProvider>
  );
}
