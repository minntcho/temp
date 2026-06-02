'use client';

import React, { createContext, useContext, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import apiClient from '@/lib/api';
import { User, decodeAuthToken, normalizeRuntimePrincipal } from './authModel';

interface AuthContextType {
  user: User | null;
  isReady: boolean;
  login: (token: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isReady, setIsReady] = useState(false);
  const router = useRouter();

  useEffect(() => {
    let isMounted = true;

    const hydrateUser = async () => {
      const token = localStorage.getItem('access_token');
      if (!token) {
        if (isMounted) setIsReady(true);
        return;
      }

      if (!decodeAuthToken(token)) {
        localStorage.removeItem('access_token');
        if (isMounted) {
          setUser(null);
          setIsReady(true);
        }
        return;
      }

      try {
        const response = await apiClient.get('/api/auth/me');
        const runtimeUser = normalizeRuntimePrincipal(response.data);
        if (!runtimeUser) throw new Error('Invalid runtime principal');
        if (isMounted) setUser(runtimeUser);
      } catch {
        localStorage.removeItem('access_token');
        if (isMounted) setUser(null);
      } finally {
        if (isMounted) setIsReady(true);
      }
    };

    hydrateUser();
    return () => {
      isMounted = false;
    };
  }, []);

  const login = async (token: string) => {
    localStorage.setItem('access_token', token);
    if (!decodeAuthToken(token)) {
      localStorage.removeItem('access_token');
      setUser(null);
      setIsReady(true);
      router.push('/login');
      return;
    }

    try {
      const response = await apiClient.get('/api/auth/me');
      const runtimeUser = normalizeRuntimePrincipal(response.data);
      if (!runtimeUser) throw new Error('Invalid runtime principal');
      setUser(runtimeUser);
      setIsReady(true);
      router.push('/dashboard');
    } catch {
      localStorage.removeItem('access_token');
      setUser(null);
      setIsReady(true);
      router.push('/login');
    }
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    setUser(null);
    setIsReady(true);
    router.push('/login');
  };

  return (
    <AuthContext.Provider value={{ user, isReady, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within AuthProvider');
  return context;
};
