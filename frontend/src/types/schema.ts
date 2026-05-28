export interface Company {
  company_id: number;
  company_name: string;
  tier_level: number; // 0: 원청사, 1: 1차, 2: 2차
}

export interface Role {
  role_id: number;
  role_name: string; // 'Buyer Admin', 'Supplier Admin', 'Operator'
}

export interface User {
  user_id: number;
  email: string;
  company_id: number;
  role_id: number;
  is_active: boolean;
}

export interface Site {
  site_id: number;
  company_id: number;
  site_name: string;
  is_active: boolean;
  note?: string;
}

export interface Campaign {
  campaign_id: number;
  campaign_code: string;
  target_sku: string;
  target_qty: number;
  pack_capacity_kwh: number;
  site_id?: number;
  deadline: string;
  status: 'OPEN' | 'CLOSED';
  created_at: string;
}

export type WorkflowStatus = 'DRAFT' | 'SUBMITTED' | 'ACCEPTED' | 'RFI_REQUESTED' | 'OVERDUE';
export type SubmissionType = 'ACTIVITY' | 'EPD' | 'COMPOSITION' | 'PROXY';
export type AllocationMethod = 'PHYSICAL_MASS' | 'PHYSICAL_MASS_TIME' | 'ECONOMIC' | 'DIRECT';

export interface Submission {
  sub_id: number;
  company_id: number;
  product_id: number;
  campaign_id?: number;
  site_id?: number;
  workflow_status: WorkflowStatus;
  dqr_level: 'Proxy' | 'Low' | 'Medium' | 'High';
  dqr_reason?: string;
  submission_type: SubmissionType;
  allocation_method?: AllocationMethod;
  total_tco2eq: number;
  reporting_month: string;
  deadline: string;
  is_proxy: boolean;
  factor_snapshot?: any;
}
