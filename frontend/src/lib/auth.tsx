import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { authApi, setAccessToken } from "@/lib/api";
import type { TokenResponse, UserSummary } from "@/types/api";

interface AuthContextValue {
  user: UserSummary | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  startDemo: () => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const applySession = useCallback((resp: TokenResponse) => {
    setAccessToken(resp.access_token);
    setUser(resp.user);
  }, []);

  useEffect(() => {
    let active = true;
    authApi
      .me()
      .then((me) => {
        if (active) setUser(me);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const resp = await authApi.login(email, password);
      applySession(resp);
    },
    [applySession],
  );

  const register = useCallback(
    async (email: string, fullName: string, password: string) => {
      const resp = await authApi.register(email, fullName, password);
      applySession(resp);
    },
    [applySession],
  );

  const startDemo = useCallback(async () => {
    const resp = await authApi.demoLogin();
    applySession(resp);
  }, [applySession]);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const me = await authApi.me();
    setUser(me);
  }, []);

  return (
    <AuthContext.Provider
      value={{ user, isLoading, login, register, startDemo, logout, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
