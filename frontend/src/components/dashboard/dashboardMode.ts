export type DashboardEnv = {
  NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE?: string | undefined;
  [key: string]: string | undefined;
};

const TRUE_VALUES = new Set(['1', 'true', 'yes', 'on']);

export function isDashboardInspectionModeEnabled(env: DashboardEnv = process.env): boolean {
  const rawValue = env.NEXT_PUBLIC_DASHBOARD_INSPECTION_MODE;
  if (!rawValue) {
    return false;
  }
  return TRUE_VALUES.has(rawValue.trim().toLowerCase());
}
