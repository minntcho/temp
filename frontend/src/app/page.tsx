'use client';

import { useAuth } from '@/components/auth/AuthProvider';
import { resolveRootRedirect } from '@/components/auth/authModel';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

export default function RootPage() {
  const { user, isReady } = useAuth();
  const router = useRouter();

  useEffect(() => {
    const target = resolveRootRedirect(user, isReady);
    if (target) {
      router.replace(target);
    }
  }, [user, isReady, router]);

  return <div className="p-10 text-center">이동 중...</div>;
}
