const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(
  /\/+$/,
  ""
);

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

export async function apiRequest(endpoint, options = {}, token = null) {
  const isFormData = options.body instanceof FormData;
  const isUrlEncoded = options.body instanceof URLSearchParams;

  const headers = {
    ...(isFormData || isUrlEncoded
      ? {}
      : { "Content-Type": "application/json" }),
    ...(isUrlEncoded
      ? { "Content-Type": "application/x-www-form-urlencoded" }
      : {}),
    ...options.headers,
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  const response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers,
  });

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
      payload?.detail ?? null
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

export async function register(email, password) {
  return apiRequest("/auth/register", {
    method: "POST",
    body: JSON.stringify({ email: email.trim(), password }),
  });
}

export async function getAccounts(token) {
  return apiRequest("/accounts", {}, token);
}

export async function createAccount({ name, bank_name }, token) {
  return apiRequest(
    "/accounts",
    {
      method: "POST",
      body: JSON.stringify({ name: name.trim(), bank_name: bank_name.trim() }),
    },
    token
  );
}

export async function deleteAccount(accountId, token) {
  return apiRequest(`/accounts/${accountId}`, { method: "DELETE" }, token);
}

export async function uploadStatement(accountId, file, token) {
  const formData = new FormData();
  formData.append("file", file);
  return apiRequest(
    `/accounts/${accountId}/imports`,
    {
      method: "POST",
      body: formData,
    },
    token
  );
}

export async function getTransactions(params = {}, token) {
  const search = new URLSearchParams();
  if (params.date_from) search.set("date_from", params.date_from);
  if (params.date_to) search.set("date_to", params.date_to);
  if (params.category_id) search.set("category_id", String(params.category_id));
  if (params.limit != null) search.set("limit", String(params.limit));
  if (params.offset != null) search.set("offset", String(params.offset));
  const query = search.toString();
  return apiRequest(`/transactions${query ? `?${query}` : ""}`, {}, token);
}

export async function updateCategory(transactionId, categoryId, token) {
  return apiRequest(
    `/transactions/${transactionId}`,
    {
      method: "PATCH",
      body: JSON.stringify({ category_id: categoryId }),
    },
    token
  );
}

export async function getCategories(token) {
  return apiRequest("/categories", {}, token);
}

export async function createCategory(name, token) {
  return apiRequest(
    "/categories",
    {
      method: "POST",
      body: JSON.stringify({ name: name.trim() }),
    },
    token
  );
}

export async function getBudgets(year, month, token) {
  const query = new URLSearchParams({
    year: String(year),
    month: String(month),
  }).toString();
  return apiRequest(`/budgets?${query}`, {}, token);
}

export async function upsertBudget({ category, monthly_limit }, token) {
  return apiRequest(
    "/budgets",
    {
      method: "PUT",
      body: JSON.stringify({
        category: category.trim(),
        monthly_limit,
      }),
    },
    token
  );
}

export async function getSpendingSummary(year, month, token) {
  const query = new URLSearchParams({
    year: String(year),
    month: String(month),
  }).toString();
  return apiRequest(`/analytics/monthly-spending?${query}`, {}, token);
}

export async function getRecurringPayments(token) {
  return apiRequest("/analytics/recurring-payments", {}, token);
}
