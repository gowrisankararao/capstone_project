import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";

import { apiJson, ApiError } from "../api/client";
import { TokenResponse, UserProfile } from "./types";

type AuthContextValue = {
  token: string | null;
  user: UserProfile | null;
  isAdmin: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  onUnauthorized: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function isTokenResponse(value: unknown): value is TokenResponse {
  return (
    typeof value === "object" &&
    value !== null &&
    "access_token" in value &&
    typeof value.access_token === "string" &&
    "token_type" in value &&
    value.token_type === "bearer"
  );
}

function isUserProfile(value: unknown): value is UserProfile {
  return (
    typeof value === "object" &&
    value !== null &&
    "id" in value &&
    typeof value.id === "number" &&
    "username" in value &&
    typeof value.username === "string" &&
    "role" in value &&
    (value.role === "admin" || value.role === "viewer") &&
    "is_active" in value &&
    value.is_active === true &&
    "created_at" in value &&
    typeof value.created_at === "string"
  );
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserProfile | null>(null);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  const onUnauthorized = useCallback(() => {
    logout();
  }, [logout]);

  const login = useCallback(async (username: string, password: string) => {
    try {
      const result: unknown = await apiJson("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      if (!isTokenResponse(result)) {
        throw new Error("Unexpected authentication response.");
      }

      const profile: unknown = await apiJson("/auth/me", {
        token: result.access_token,
      });
      if (!isUserProfile(profile)) {
        throw new Error("Unexpected profile response.");
      }
      setToken(result.access_token);
      setUser(profile);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        throw new Error("Sign-in failed. Check your username and password.");
      }
      if (error instanceof ApiError && error.status === 0) {
        throw new Error(error.message);
      }
      if (error instanceof Error && error.message === "Unexpected profile response.") {
        throw error;
      }
      throw new Error("Unable to sign in right now. Please try again.");
    }
  }, []);

  const value = useMemo(
    () => ({
      token,
      user,
      isAdmin: user?.role === "admin",
      login,
      logout,
      onUnauthorized,
    }),
    [token, user, login, logout, onUnauthorized],
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const auth = useContext(AuthContext);
  if (!auth) {
    throw new Error("useAuth must be used within AuthProvider.");
  }
  return auth;
}

export function useOptionalAuth(): AuthContextValue | null {
  return useContext(AuthContext);
}
