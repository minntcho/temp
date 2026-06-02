'use client';

import React, { createContext, useContext, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { User, decodeAuthToken } from './authModel';

interface AuthContextType {
  user: User | null;
  isReady: boolean;
  login: (token: string) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isReady, setIsReady] = useState(false);
  const router = useRouter();

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (token) {
      const decodedUser = decodeAuthToken(token);
      if (decodedUser) {
        setUser(decodedUser);
      } else {
        localStorage.removeItem('access_token');
      }
    }
    setIsReady(true);
  }, []);

  const login = (token: string) => {
    localStorage.setItem('access_token', token);
    const decodedUser = decodeAuthToken(token);
    if (!decodedUser) {
      localStorage.removeItem('access_token');
      setUser(null);
      setIsReady(true);
      router.push('/login');
      return;
    }

    setUser(decodedUser);
    setIsReady(true);
    router.push('/dashboard');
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
