import { Navigate } from "react-router-dom";
import { canAccess } from "../auth/access.js";
import { useAuth } from "../auth/AuthContext.jsx";

export function ProtectedRoute({ allowedRoles, children }) {
  const { user } = useAuth();
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (allowedRoles && !canAccess(user.role, allowedRoles)) {
    return <p className="error">You do not have permission to view this page.</p>;
  }
  return children;
}
