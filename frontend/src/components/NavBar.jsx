import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext.jsx";
import { getNavItemsForRole } from "../utils/staffHelpers.js";

export function NavBar({ cartCount }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const items = getNavItemsForRole(user?.role);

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
        {items.map((item) => (
          <Link key={item.to} to={item.to}>
            {item.to === "/checkout" ? `${item.label} (${cartCount})` : item.label}
          </Link>
        ))}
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
