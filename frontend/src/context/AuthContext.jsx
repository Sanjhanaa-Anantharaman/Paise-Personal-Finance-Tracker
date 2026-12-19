import { createContext, useCallback, useContext, useMemo, useState } from "react";

const TOKEN_KEY = "paise_token";
const EMAIL_KEY = "paise_email";

const AuthContext = createContext(null);

function decodeTokenExp(token) {
  try {
    const payloadPart = token.split(".")[1];
    if (!payloadPart) return null;
    const decoded = JSON.parse(
      atob(payloadPart.replace(/-/g, "+").replace(/_/g, "/"))
    );
    return typeof decoded.exp === "number" ? decoded.exp * 1000 : null;
  } catch {
    return null;
  }
}

function readInitialToken() {
  try {
    const stored = localStorage.getItem(TOKEN_KEY);
    if (!stored) return null;
    const expMs = decodeTokenExp(stored);
    if (expMs && expMs <= Date.now()) {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(EMAIL_KEY);
      return null;
    }
    return stored;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [token, setToken] = useState(readInitialToken);
  const [email, setEmail] = useState(() => {
    try {
      return localStorage.getItem(EMAIL_KEY) || "";
    } catch {
      return "";
    }
  });

  const signIn = useCallback((nextToken, userEmail) => {
    setToken(nextToken);
    setEmail(userEmail || "");
    try {
      localStorage.setItem(TOKEN_KEY, nextToken);
      if (userEmail) {
        localStorage.setItem(EMAIL_KEY, userEmail);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const signOut = useCallback(() => {
    setToken(null);
    setEmail("");
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(EMAIL_KEY);
    } catch {
      // ignore storage errors
    }
  }, []);

  const value = useMemo(
    () => ({
      token,
      email,
      isAuthenticated: Boolean(token),
      signIn,
      signOut,
    }),
    [token, email, signIn, signOut]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
