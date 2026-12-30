import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  TOKEN_STORAGE_KEY,
  registerUnauthorizedHandler,
} from '../services/apiClient';
import { authApi } from '../services/supplyChainApi';
import type { User, UserRole } from '../types/api';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<User | null>;
  hasRole: (...roles: UserRole[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(() =>
    window.localStorage.getItem(TOKEN_STORAGE_KEY),
  );
  const [isLoading, setIsLoading] = useState(true);
  const lastRefreshRef = useRef<number>(0);

  const clearSession = useCallback(() => {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(clearSession);
  }, [clearSession]);

  const refreshUser = useCallback(async (): Promise<User | null> => {
    const saved = window.localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!saved) return null;
    try {
      const me = await authApi.me();
      lastRefreshRef.current = Date.now();
      setUser(me);
      setToken(saved);
      return me;
    } catch {
      clearSession();
      return null;
    }
  }, [clearSession]);

  useEffect(() => {
    let active = true;
    async function restore() {
      const saved = window.localStorage.getItem(TOKEN_STORAGE_KEY);
      if (!saved) {
        if (active) setIsLoading(false);
        return;
      }
      try {
        const me = await authApi.me();
        if (active) {
          lastRefreshRef.current = Date.now();
          setUser(me);
          setToken(saved);
        }
      } catch {
        if (active) clearSession();
      } finally {
        if (active) setIsLoading(false);
      }
    }
    void restore();
    return () => {
      active = false;
    };
  }, [clearSession]);

  // Refresh permissions when the user returns to the tab (throttled to 30s)
  // so backend role updates propagate without forcing a manual logout/login.
  useEffect(() => {
    function handleFocus() {
      if (!window.localStorage.getItem(TOKEN_STORAGE_KEY)) return;
      if (Date.now() - lastRefreshRef.current < 30_000) return;
      void refreshUser();
    }
    window.addEventListener('focus', handleFocus);
    return () => window.removeEventListener('focus', handleFocus);
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await authApi.login(email, password);
    lastRefreshRef.current = Date.now();
    window.localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  }, []);

  const register = useCallback(async (email: string, fullName: string, password: string) => {
    const res = await authApi.register(email, fullName, password);
    lastRefreshRef.current = Date.now();
    window.localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
    setToken(res.access_token);
    setUser(res.user);
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      // Proceed with local clear even if token already expired
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const hasRole = useCallback(
    (...roles: UserRole[]) => (user ? roles.includes(user.role) : false),
    [user],
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        isAuthenticated: Boolean(user && token),
        login,
        register,
        logout,
        refreshUser,
        hasRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
