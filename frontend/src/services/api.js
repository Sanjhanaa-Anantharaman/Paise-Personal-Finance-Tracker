const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/+$/,
  ""
);
const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
let csrfToken = null;

export class ApiError extends Error {
  constructor(message, status, detail = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

function extractErrorMessage(payload, status) {
  if (!payload) {
    return `Request failed (${status})`;
  }
  const error = payload.error;
  if (error && typeof error.message === "string") {
    return error.message;
  }
  const detail = payload.detail;
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item) => item?.msg || JSON.stringify(item))
      .join(" • ");
  }
  if (detail && typeof detail === "object") {
    if (typeof detail.message === "string") {
      return detail.message;
    }
  }
  if (typeof payload.message === "string") {
    return payload.message;
  }
  return `Request failed (${status})`;
}

async function requestCsrfToken() {
  const response = await fetch(`${API_URL}/auth/csrf`, {
    credentials: "include",
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(
      extractErrorMessage(payload, response.status),
      response.status,
      payload?.error ?? null
    );
  }
  if (typeof payload?.csrf_token !== "string") {
    throw new ApiError("Could not initialize request security.", response.status);
  }
  csrfToken = payload.csrf_token;
  return csrfToken;
}

export async function apiRequest(endpoint, options = {}) {
  const isFormData = options.body instanceof FormData;
  const isUrlEncoded = options.body instanceof URLSearchParams;
  const method = (options.method || "GET").toUpperCase();

  const headers = {
    ...(isFormData || isUrlEncoded
      ? {}
      : { "Content-Type": "application/json" }),
    ...(isUrlEncoded
      ? { "Content-Type": "application/x-www-form-urlencoded" }
      : {}),
    ...options.headers,
  };

  if (UNSAFE_METHODS.has(method)) {
    headers["X-CSRF-Token"] = csrfToken || (await requestCsrfToken());
  }

  const sendRequest = () =>
    fetch(`${API_URL}${endpoint}`, {
      ...options,
      credentials: "include",
      headers,
    });

  let response = await sendRequest();
  if (UNSAFE_METHODS.has(method) && response.status === 403) {
    const payload = await response.clone().json().catch(() => null);
    if (payload?.error?.code === "CSRF_FAILED") {
      headers["X-CSRF-Token"] = await requestCsrfToken();
      response = await sendRequest();
    }
  }

  if (!response.ok) {
    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    throw new ApiError(
      extractErrorMessage(payload, response.status),
      response.status,
      payload?.error ?? payload?.detail ?? null
    );
  }

  if (response.status === 204) {
    return null;
  }
  return response.json();
}

export async function login(email, password) {
  const body = new URLSearchParams({
    username: email.trim(),
    password,
  });
  return apiRequest("/auth/login", { method: "POST", body });
}

export async function logout() {
  await apiRequest("/auth/logout", { method: "POST" });
  csrfToken = null;
}

export async function getCurrentUser() {
  return apiRequest("/auth/me");
}

export async function register(email, password) {
  return apiRequest("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email: email.trim(), password }),
  });
}

export async function getAccounts() {
  return apiRequest("/accounts");
}

export async function createAccount({ name, bank_name }) {
  return apiRequest(
    "/accounts",
    {
      method: "POST",
      body: JSON.stringify({ name: name.trim(), bank_name: bank_name.trim() }),
    }
  );
}

export async function deleteAccount(accountId) {
  return apiRequest(`/accounts/${accountId}`, { method: "DELETE" });
}

export async function uploadStatement(accountId, file) {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest(
    `/accounts/${accountId}/imports`,
    {
      method: "POST",
      body: formData,
    }
  );
}

export async function getTransactions(params = {}) {
  const search = new URLSearchParams();
  if (params.date_from) search.set("date_from", params.date_from);
  if (params.date_to) search.set("date_to", params.date_to);
  if (params.category_id) search.set("category_id", String(params.category_id));
  if (params.limit != null) search.set("limit", String(params.limit));
  if (params.offset != null) search.set("offset", String(params.offset));
  const query = search.toString();
  return apiRequest(`/transactions${query ? `?${query}` : ""}`);
}

export async function updateCategory(transactionId, categoryId) {
  return apiRequest(
    `/transactions/${transactionId}`,
    {
      method: "PATCH",
      body: JSON.stringify({ category_id: categoryId }),
    }
  );
}

export async function getCategories() {
  return apiRequest("/categories");
}

export async function createCategory(name) {
  return apiRequest(
    "/categories",
    {
      method: "POST",
      body: JSON.stringify({ name: name.trim() }),
    }
  );
}

export async function getBudgets(year, month) {
  const query = new URLSearchParams({
    year: String(year),
    month: String(month),
  }).toString();
  return apiRequest(`/budgets?${query}`);
}

export async function upsertBudget({ category, monthly_limit }) {
  return apiRequest(
    "/budgets",
    {
      method: "PUT",
      body: JSON.stringify({
        category: category.trim(),
        monthly_limit,
      }),
    }
  );
}

export async function getSpendingSummary(year, month) {
  const query = new URLSearchParams({
    year: String(year),
    month: String(month),
  }).toString();
  return apiRequest(`/analytics/monthly-spending?${query}`);
}

export async function getRecurringPayments() {
  return apiRequest("/analytics/recurring-payments");
}
