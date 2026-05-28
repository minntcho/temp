'use client';

import React, { createContext, useContext, useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';

interface User {
  email: string;
  tier_level: number;
  company_id: number;
}

interface AuthContextType {
  user: User | null;
  login: (token: string) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const router = useRouter();

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    if (token) {
      // 실제로는 토큰 디코딩 로직(jwt-decode 등)이 필요함
      // 여기서는 예시를 위해 단순화
      try {
        const payload = JSON.parse(atob(token.split('.')[1]));
        setUser({
          email: payload.sub,
          tier_level: payload.tier_level,
          company_id: payload.company_id,
        });
      } catch (e) {
        localStorage.removeItem('access_token');
      }
    }
  }, []);

  const login = (token: string) => {
    localStorage.setItem('access_token', token);
    const payload = JSON.parse(atob(token.split('.')[1]));
    setUser({
      email: payload.sub,
      tier_level: payload.tier_level,
      company_id: payload.company_id,
    });
    router.push('/dashboard');
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    setUser(null);
    router.push('/login');
  };

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within AuthProvider');
  return context;
};
