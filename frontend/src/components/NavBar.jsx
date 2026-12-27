import { Link, useNavigate } from "react-router-dom";
import { canAccess } from "../auth/access.js";
import { useAuth } from "../auth/AuthContext.jsx";

export function NavBar({ cartCount }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <nav className="navbar">
      <div className="nav-links">
        <Link to="/" className="brand">
          Cloud Kitchen
        </Link>
        <Link to="/">Menu</Link>
        {canAccess(user?.role, ["CUSTOMER"]) && (
          <>
            <Link to="/checkout">Checkout ({cartCount})</Link>
            <Link to="/orders">My Orders</Link>
          </>
        )}
      </div>
      <div className="nav-links">
        {user ? (
          <>
            <span className="muted">
              {user.name} ({user.role})
            </span>
            <button type="button" className="btn-secondary" onClick={handleLogout}>
              Logout
            </button>
          </>
        ) : (
          <>
            <Link to="/login">Login</Link>
            <Link to="/register">Register</Link>
          </>
        )}
      </div>
    </nav>
  );
}
