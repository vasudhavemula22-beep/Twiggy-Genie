import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, apiUrl, getStoredToken, setStoredToken } from '../services/api';
import type { Cart, Order, User } from '../types';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  cart: Cart | null;
  latestOrderUpdate: Order | null;
  loading: boolean;
  refreshUser: () => Promise<void>;
  refreshCart: () => Promise<void>;
  setCart: React.Dispatch<React.SetStateAction<Cart | null>>;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    diet: string;
    allergens: string[];
    default_budget: number;
    city: string;
    address_line1?: string;
    pincode?: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [user, setUser] = useState<User | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [latestOrderUpdate, setLatestOrderUpdate] = useState<Order | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshCart = useCallback(async () => {
    if (!getStoredToken()) {
      setCart(null);
      return;
    }
    try {
      const c = await api.getCart();
      setCart(c);
    } catch {
      // ignore if logged out
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const t = getStoredToken();
    if (!t) {
      setUser(null);
      setCart(null);
      setLatestOrderUpdate(null);
      setLoading(false);
      return;
    }
    try {
      const u = await api.me();
      setUser(u);
      setToken(t);
      await refreshCart();
    } catch {
      setStoredToken(null);
      setToken(null);
      setUser(null);
      setCart(null);
      setLatestOrderUpdate(null);
    } finally {
      setLoading(false);
    }
  }, [refreshCart]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  // Live SSE subscription for real-time cart & order tracking updates (G3)
  useEffect(() => {
    if (!token || !user) {
      setLatestOrderUpdate(null);
      return;
    }
    let active = true;
    const es = new EventSource(apiUrl(`/api/events/stream?token=${encodeURIComponent(token)}`));
    es.addEventListener('cart_update', (e: MessageEvent) => {
      if (!active) return;
      try {
        setCart(JSON.parse(e.data));
      } catch {
        // ignore
      }
    });
    es.addEventListener('order_update', (e: MessageEvent) => {
      if (!active) return;
      try {
        setLatestOrderUpdate(JSON.parse(e.data));
      } catch {
        // ignore
      }
    });
    return () => {
      active = false;
      es.close();
      setLatestOrderUpdate(null);
    };
  }, [token, user?.id]);

  const login = async (email: string, password: string) => {
    const res = await api.login(email, password);
    setLatestOrderUpdate(null);
    setStoredToken(res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    await refreshCart();
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    diet: string;
    allergens: string[];
    default_budget: number;
    city: string;
    address_line1?: string;
    pincode?: string;
  }) => {
    const res = await api.register(payload);
    setLatestOrderUpdate(null);
    setStoredToken(res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    await refreshCart();
  };

  const logout = async () => {
    try {
      if (getStoredToken()) await api.logout();
    } catch {
      // proceed with client logout
    }
    setStoredToken(null);
    setToken(null);
    setUser(null);
    setCart(null);
    setLatestOrderUpdate(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, token, cart, latestOrderUpdate, loading, refreshUser, refreshCart, setCart, login, register, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
