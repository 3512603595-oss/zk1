import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import * as authApi from "../api/auth";
import { getToken, setToken } from "../api/client";
import type { User } from "../types";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  initializing: boolean;
  login: (username: string, password: string) => Promise<User>;
  loginWithKey: (apiKey: string) => Promise<{ user: User; created: boolean }>;
  register: (username: string, password: string) => Promise<User>;
  logout: () => void;
  updateUser: (patch: Partial<User>) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setTokenState] = useState<string | null>(() => getToken());
  const [user, setUser] = useState<User | null>(null);
  const [initializing, setInitializing] = useState<boolean>(() => Boolean(getToken()));

  useEffect(() => {
    let active = true;
    const t = getToken();
    if (!t) {
      setInitializing(false);
      return;
    }
    authApi
      .fetchMe()
      .then((me) => {
        if (active) setUser(me);
      })
      .catch(() => {
        if (active) {
          setToken(null);
          setTokenState(null);
          setUser(null);
        }
      })
      .finally(() => {
        if (active) setInitializing(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const onUnauthorized = () => {
      setTokenState(null);
      setUser(null);
    };
    window.addEventListener("auth:unauthorized", onUnauthorized);
    return () => window.removeEventListener("auth:unauthorized", onUnauthorized);
  }, []);

  const applyAuth = useCallback((accessToken: string, u: User) => {
    setToken(accessToken);
    setTokenState(accessToken);
    setUser(u);
  }, []);

  const login = useCallback(
    async (username: string, password: string) => {
      const res = await authApi.login(username, password);
      applyAuth(res.access_token, res.user);
      return res.user;
    },
    [applyAuth],
  );

  const loginWithKey = useCallback(
    async (apiKey: string) => {
      const res = await authApi.loginByKey(apiKey);
      applyAuth(res.access_token, res.user);
      return { user: res.user, created: res.created };
    },
    [applyAuth],
  );

  const register = useCallback(
    async (username: string, password: string) => {
      const res = await authApi.register(username, password);
      applyAuth(res.access_token, res.user);
      return res.user;
    },
    [applyAuth],
  );

  const logout = useCallback(() => {
    setToken(null);
    setTokenState(null);
    setUser(null);
  }, []);

  const updateUser = useCallback((patch: Partial<User>) => {
    setUser((prev) => (prev ? { ...prev, ...patch } : prev));
  }, []);

  const value = useMemo(
    () => ({ user, token, initializing, login, loginWithKey, register, logout, updateUser }),
    [user, token, initializing, login, loginWithKey, register, logout, updateUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
