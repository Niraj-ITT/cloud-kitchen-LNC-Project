export class ApiError extends Error {
  constructor(code, message, status, details = null) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

export function getStoredToken() {
  return sessionStorage.getItem("kitchen_token");
}

export function setStoredToken(token) {
  if (token) {
    sessionStorage.setItem("kitchen_token", token);
  } else {
    sessionStorage.removeItem("kitchen_token");
  }
}

export async function request(path, options = {}) {
  const { method = "GET", body, token = getTokenSafe(), fetchImpl = fetch } = options;
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetchImpl(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (response.status === 204) {
    return null;
  }

  const payload = await response.json();
  if (!response.ok) {
    throw new ApiError(
      payload.error || "REQUEST_FAILED",
      payload.message || "Request failed.",
      response.status,
      payload.details || null
    );
  }
  return payload;
}

function getTokenSafe() {
  if (typeof sessionStorage === "undefined") {
    return null;
  }
  return getStoredToken();
}
