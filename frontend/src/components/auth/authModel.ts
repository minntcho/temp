export interface User {
  email: string;
  tier_level: number;
  company_id: number;
}

export function decodeAuthToken(token: string): User | null {
  const payloadSegment = token.split('.')[1];
  if (!payloadSegment) return null;

  try {
    const normalized = payloadSegment.replace(/-/g, '+').replace(/_/g, '/');
    const paddingLength = (4 - (normalized.length % 4)) % 4;
    const payload = JSON.parse(atob(normalized.padEnd(normalized.length + paddingLength, '=')));

    if (typeof payload.sub !== 'string') return null;
    if (typeof payload.tier_level !== 'number') return null;
    if (typeof payload.company_id !== 'number') return null;

    return {
      email: payload.sub,
      tier_level: payload.tier_level,
      company_id: payload.company_id,
    };
  } catch {
    return null;
  }
}

export function resolveRootRedirect(user: User | null, isReady: boolean): '/login' | '/dashboard' | null {
  if (!isReady) return null;
  return user ? '/dashboard' : '/login';
}

export function resolveDashboardRedirect({
  user,
  isReady,
  inspectionMode,
}: {
  user: User | null;
  isReady: boolean;
  inspectionMode: boolean;
}): '/login' | null {
  if (!isReady || user || inspectionMode) return null;
  return '/login';
}
