"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import {
  DemoUser,
  loginStudent,
  registerStudent,
  RegisterRequest,
} from "@/lib/api";

interface AuthContextValue {
  user: DemoUser | null;
  token: string | null;
  isHydrated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: RegisterRequest) => Promise<void>;
  selectDemoUser: (demoUser: DemoUser) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

const TOKEN_KEY = "cluecraft_token";
const USER_KEY = "cluecraft_user";

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<DemoUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isHydrated, setIsHydrated] = useState(false);

  useEffect(() => {
    try {
      const savedToken = localStorage.getItem(TOKEN_KEY);
      const savedUser = localStorage.getItem(USER_KEY);
      if (savedToken) setToken(savedToken);
      if (savedUser) setUser(JSON.parse(savedUser) as DemoUser);
    } catch {
      // Ignore corrupted localStorage entries.
    } finally {
      setIsHydrated(true);
    }
  }, []);

  const persistAuth = useCallback((nextUser: DemoUser, nextToken: string | null) => {
    setUser(nextUser);
    setToken(nextToken);
    if (typeof window !== "undefined") {
      localStorage.setItem(USER_KEY, JSON.stringify(nextUser));
      if (nextToken) {
        localStorage.setItem(TOKEN_KEY, nextToken);
      } else {
        localStorage.removeItem(TOKEN_KEY);
      }
    }
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await loginStudent({ email, password });
      persistAuth(res.user, res.access_token);
    },
    [persistAuth]
  );

  const register = useCallback(
    async (payload: RegisterRequest) => {
      const res = await registerStudent(payload);
      persistAuth(res.user, res.access_token);
    },
    [persistAuth]
  );

  const selectDemoUser = useCallback(
    (demoUser: DemoUser) => {
      persistAuth(demoUser, null);
    },
    [persistAuth]
  );

  const logout = useCallback(() => {
    setUser(null);
    setToken(null);
    if (typeof window !== "undefined") {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isHydrated,
        login,
        register,
        selectDemoUser,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
