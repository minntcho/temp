export type GovernanceRowSource = 'api' | 'inspection' | 'empty';

export interface GovernanceRowResolution<T> {
  visibleSubmissions: T[];
  source: GovernanceRowSource;
  isUsingDemoRows: boolean;
}

export function resolveVisibleGovernanceSubmissions<T extends { __demo?: boolean }>({
  submissions,
  demoSubmissions,
  showInspectionData,
}: {
  submissions?: T[] | null;
  demoSubmissions: T[];
  showInspectionData: boolean;
}): GovernanceRowResolution<T> {
  const apiRows = submissions ?? [];

  if (showInspectionData) {
    return {
      visibleSubmissions: [...apiRows, ...demoSubmissions],
      source: 'inspection',
      isUsingDemoRows: demoSubmissions.length > 0,
    };
  }

  if (apiRows.length > 0) {
    return {
      visibleSubmissions: apiRows,
      source: 'api',
      isUsingDemoRows: false,
    };
  }

  return {
    visibleSubmissions: [],
    source: 'empty',
    isUsingDemoRows: false,
  };
}
