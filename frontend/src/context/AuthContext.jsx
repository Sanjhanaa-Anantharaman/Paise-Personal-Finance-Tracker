import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { getCurrentUser, logout } from "../services/api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authError, setAuthError] = useState("");

  const refreshSession = useCallback(async () => {
    setAuthLoading(true);
    setAuthError("");
    try {
      setUser(await getCurrentUser());
    } catch (error) {
      setUser(null);
      if (error?.status !== 401) {
        setAuthError(error?.message || "Could not check your sign-in status.");
      }
    } finally {
      setAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const signIn = useCallback((signedInUser) => {
    setUser(signedInUser);
    setAuthError("");
  }, []);

  const signOut = useCallback(async () => {
    setUser(null);
    setAuthError("");
    try {
      await logout();
    } catch (error) {
      setAuthError(error?.message || "Could not complete sign out.");
    }
  }, []);

  const value = useMemo(
    () => ({
      email: user?.email || "",
      isAuthenticated: Boolean(user),
      authLoading,
      authError,
      refreshSession,
      signIn,
      signOut,
    }),
    [user, authLoading, authError, refreshSession, signIn, signOut]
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
