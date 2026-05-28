'use client';

import { useAuth } from '@/components/auth/AuthProvider';
import { redirect } from 'next/navigation';
import { useEffect } from 'react';

export default function RootPage() {
  const { user } = useAuth();

  useEffect(() => {
    if (!user) {
      redirect('/login');
    } else {
      redirect('/dashboard');
    }
  }, [user]);

  return <div className="p-10 text-center">이동 중...</div>;
}
