export type Capability = string;

export interface TokenPrincipal {
  email: string;
}

export interface User {
  user_id: number;
  email: string;
  tier_level: number | null;
  company_id: number;
  company_name: string;
  roles: string[];
  capabilities: Capability[];
}

export function decodeAuthToken(token: string): TokenPrincipal | null {
  const payloadSegment = token.split('.')[1];
  if (!payloadSegment) return null;

  try {
    const normalized = payloadSegment.replace(/-/g, '+').replace(/_/g, '/');
    const paddingLength = (4 - (normalized.length % 4)) % 4;
    const payload = JSON.parse(atob(normalized.padEnd(normalized.length + paddingLength, '=')));

    if (typeof payload.sub !== 'string') return null;
    if (typeof payload.company_id !== 'number') return null;
    if (typeof payload.principal_version !== 'number') return null;

    return {
      email: payload.sub,
    };
  } catch {
    return null;
  }
}

export function normalizeRuntimePrincipal(payload: any): User | null {
  if (!payload || typeof payload !== 'object') return null;
  if (!payload.user || typeof payload.user !== 'object') return null;
  if (!payload.company || typeof payload.company !== 'object') return null;
  if (!Array.isArray(payload.roles)) return null;
  if (!Array.isArray(payload.capabilities)) return null;
  if (typeof payload.user.user_id !== 'number') return null;
  if (typeof payload.user.email !== 'string') return null;
  if (typeof payload.company.company_id !== 'number') return null;
  if (typeof payload.company.name !== 'string') return null;
  if (payload.supply_chain_tier !== null && typeof payload.supply_chain_tier !== 'number') return null;
  if (!payload.roles.every((role: unknown) => typeof role === 'string')) return null;
  if (!payload.capabilities.every((capability: unknown) => typeof capability === 'string')) return null;

  return {
    user_id: payload.user.user_id,
    email: payload.user.email,
    tier_level: payload.supply_chain_tier,
    company_id: payload.company.company_id,
    company_name: payload.company.name,
    roles: [...payload.roles],
    capabilities: [...payload.capabilities],
  };
}

export function userHasCapability(user: User | null, capability: Capability): boolean {
  return !!user?.capabilities.includes(capability);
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
