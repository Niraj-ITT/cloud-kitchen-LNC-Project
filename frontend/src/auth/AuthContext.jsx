import { createContext, useContext, useState } from "react";
import { getStoredToken, request, setStoredToken } from "../api/client.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const raw = sessionStorage.getItem("kitchen_user");
    return raw ? JSON.parse(raw) : null;
  });
  const [token, setToken] = useState(() => getStoredToken());

  async function login(email, password) {
    const data = await request("/api/auth/login", {
      method: "POST",
      body: { email, password },
      token: null,
    });
    const nextUser = { name: data.name, role: data.role, email };
    setStoredToken(data.token);
    sessionStorage.setItem("kitchen_user", JSON.stringify(nextUser));
    setToken(data.token);
    setUser(nextUser);
    return nextUser;
  }

  async function register(payload) {
    return request("/api/auth/register", {
      method: "POST",
      body: payload,
      token: null,
    });
  }

  function logout() {
    setStoredToken(null);
    sessionStorage.removeItem("kitchen_user");
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, token, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
