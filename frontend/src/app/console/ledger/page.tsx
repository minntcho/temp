'use client';

import React, { useState } from 'react';
import {
  ArrowDownCircle,
  CheckCircle2,
  Database,
  Download,
  FileCheck2,
  Fingerprint,
  History,
  Link as LinkIcon,
  Lock,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { cn } from '@/lib/utils';

type LedgerBlock = {
  ledger_id: number;
  sub_id: number;
  company_name: string;
  reporting_month: string;
  total_tco2eq: number;
  block_hash: string;
  previous_hash: string;
  created_at: string;
  is_verified: boolean;
};

type AuditTrail = {
  audit_id: number;
  target_table: string;
  target_id: number;
  action_type: 'INSERT' | 'UPDATE' | 'VERIFY' | 'REJECT';
  action_by: string;
  action_date: string;
  details: string;
};

const mockLedgerBlocks: LedgerBlock[] = [
  {
    ledger_id: 1042,
    sub_id: 501,
    company_name: 'TechCore Materials',
    reporting_month: '2026-04',
    total_tco2eq: 14520.5,
    block_hash: '0x9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
    previous_hash: '0x3e23e8160039594a33894f6564e1b1348bbd7a0088d42c4acb73eeaed59c009d',
    created_at: '2026-05-30T10:15:22Z',
    is_verified: true,
  },
  {
    ledger_id: 1041,
    sub_id: 498,
    company_name: 'EcoBlue Cases',
    reporting_month: '2026-04',
    total_tco2eq: 8230.1,
    block_hash: '0x3e23e8160039594a33894f6564e1b1348bbd7a0088d42c4acb73eeaed59c009d',
    previous_hash: '0x5b3c93d2f4e1a0c9b8d7e6f50123456789abcdef0123456789abcdef01234567',
    created_at: '2026-05-29T16:42:01Z',
    is_verified: true,
  },
];

const mockAuditTrails: AuditTrail[] = [
  {
    audit_id: 5092,
    target_table: 'submissions',
    target_id: 501,
    action_type: 'VERIFY',
    action_by: 'Governance service',
    action_date: '2026-05-30T10:15:25Z',
    details: 'Submission accepted and artifact snapshot recorded.',
  },
  {
    audit_id: 5091,
    target_table: 'submissions',
    target_id: 501,
    action_type: 'UPDATE',
    action_by: 'Buyer Admin',
    action_date: '2026-05-30T10:15:22Z',
    details: 'Workflow status changed from SUBMITTED to ACCEPTED.',
  },
  {
    audit_id: 5088,
    target_table: 'submissions',
    target_id: 501,
    action_type: 'INSERT',
    action_by: 'Supplier Admin',
    action_date: '2026-05-28T09:00:11Z',
    details: 'PCF activity-data submission created.',
  },
];

export default function LedgerPage() {
  const [searchQuery, setSearchQuery] = useState('');

  const audits = mockAuditTrails.filter((audit) => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return true;
    return `${audit.action_type} ${audit.action_by} ${audit.details}`.toLowerCase().includes(query);
  });

  const formatKST = (dateString: string) => {
    const date = new Date(dateString);
    const kstDate = new Date(date.getTime() + 9 * 60 * 60 * 1000);
    const pad = (value: number) => String(value).padStart(2, '0');

    return `${kstDate.getUTCFullYear()}. ${pad(kstDate.getUTCMonth() + 1)}. ${pad(kstDate.getUTCDate())}. ${pad(kstDate.getUTCHours())}:${pad(kstDate.getUTCMinutes())}:${pad(kstDate.getUTCSeconds())} KST`;
  };

  return (
    <div className="mx-auto max-w-[1440px] space-y-8 px-6 py-10 lg:px-10">
      <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
        <div>
          <h1 className="flex items-center gap-3 text-3xl font-black tracking-tight text-slate-900">
            <ShieldCheck className="text-emerald-600" size={32} />
            Governance Ledger
            <span className="ml-2 rounded-full border border-emerald-100 bg-emerald-50 px-3 py-1 text-sm font-bold uppercase tracking-widest text-emerald-600">
              Rough Shell
            </span>
          </h1>
          <p className="mt-2 max-w-3xl text-sm font-medium text-slate-500">
            Imported console view for browsing accepted submissions, snapshot hashes, and audit events. The live
            authority model still belongs to the current temp backend.
          </p>
        </div>

        <button className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-5 py-2.5 text-xs font-black uppercase tracking-widest text-slate-600 shadow-sm transition-all hover:bg-slate-50">
          <Download size={16} />
          Export Ledger
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
        <div className="space-y-4 rounded-[28px] border border-slate-700 bg-gradient-to-br from-slate-900 to-slate-800 p-6 text-white shadow-lg">
          <div className="flex items-center justify-between">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/10 text-emerald-400">
              <Database size={24} />
            </div>
            <span className="rounded-lg border border-emerald-500/30 bg-emerald-500/20 px-2 py-1 text-[10px] font-black uppercase tracking-widest text-emerald-300">
              Imported
            </span>
          </div>
          <div>
            <p className="text-xs font-black uppercase tracking-[0.1em] text-slate-400">Snapshot Blocks</p>
            <h3 className="mt-1 text-3xl font-black">
              1,042 <span className="text-lg font-medium text-slate-500">blocks</span>
            </h3>
          </div>
        </div>

        <div className="space-y-4 rounded-[28px] border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-600">
              <CheckCircle2 size={24} />
            </div>
            <span className="rounded-lg bg-emerald-50 px-2 py-1 text-[10px] font-black uppercase tracking-widest text-emerald-600">
              Verified
            </span>
          </div>
          <div>
            <p className="text-xs font-black uppercase tracking-[0.1em] text-slate-400">Sample Integrity</p>
            <h3 className="mt-1 text-3xl font-black text-slate-900">
              100% <span className="text-lg font-medium text-slate-300">ok</span>
            </h3>
          </div>
        </div>

        <div className="space-y-4 rounded-[28px] border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-50 text-blue-600">
              <History size={24} />
            </div>
            <span className="rounded-lg bg-blue-50 px-2 py-1 text-[10px] font-black uppercase tracking-widest text-blue-600">
              Latest
            </span>
          </div>
          <div>
            <p className="text-xs font-black uppercase tracking-[0.1em] text-slate-400">Last Snapshot</p>
            <h3 className="mt-1 text-xl font-black text-slate-900">{formatKST(mockLedgerBlocks[0].created_at)}</h3>
            <p className="mt-1 text-xs font-bold text-blue-500">Demo data only</p>
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <h3 className="flex items-center gap-2 text-lg font-black text-slate-900">
          <LinkIcon className="text-slate-400" size={20} />
          Ledger Chain
        </h3>
        <div className="relative overflow-hidden rounded-[32px] border border-slate-200 bg-slate-50 p-8 shadow-inner">
          <div className="absolute bottom-8 left-[39px] top-8 z-0 w-0.5 bg-slate-300" />

          <div className="relative z-10 space-y-8">
            {mockLedgerBlocks.map((block) => (
              <div key={block.ledger_id} className="flex gap-6">
                <div className="flex shrink-0 flex-col items-center">
                  <div className="relative z-10 flex h-12 w-12 items-center justify-center rounded-2xl border-4 border-slate-50 bg-slate-900 shadow-md">
                    <Lock className="text-emerald-400" size={20} />
                  </div>
                </div>

                <div className="group flex-1 rounded-[24px] border border-slate-200 bg-white p-6 shadow-sm transition-shadow hover:shadow-md">
                  <div className="mb-4 flex flex-col justify-between gap-4 border-b border-slate-100 pb-4 md:flex-row md:items-start">
                    <div>
                      <div className="mb-1 flex items-center gap-3">
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-black uppercase tracking-widest text-slate-600">
                          Block #{block.ledger_id}
                        </span>
                        <h4 className="text-lg font-black text-slate-900">{block.company_name}</h4>
                      </div>
                      <p className="text-sm font-bold text-slate-500">
                        Month: {block.reporting_month} | Emissions:{' '}
                        <span className="font-black text-emerald-600">
                          {block.total_tco2eq.toLocaleString()} tCO2eq
                        </span>
                      </p>
                    </div>

                    <div className="flex shrink-0 items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-black text-emerald-700 shadow-sm">
                      <ShieldCheck size={16} className="text-emerald-500" />
                      Snapshot Verified
                    </div>
                  </div>

                  <div className="space-y-3 rounded-xl border border-slate-100 bg-slate-50 p-4 font-mono text-xs">
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                      <span className="w-24 shrink-0 text-[10px] font-black uppercase tracking-widest text-slate-400">
                        Current Hash
                      </span>
                      <span className="w-full break-all rounded border border-slate-200 bg-white px-2 py-1 font-bold text-slate-700">
                        {block.block_hash}
                      </span>
                    </div>
                    <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                      <span className="w-24 shrink-0 text-[10px] font-black uppercase tracking-widest text-slate-400">
                        Previous
                      </span>
                      <span className="w-full break-all text-slate-500">{block.previous_hash}</span>
                    </div>
                    <div className="mt-2 flex items-center gap-2 text-[10px] font-black uppercase text-slate-400">
                      <Fingerprint size={14} className="text-slate-400" />
                      Created: {formatKST(block.created_at)}
                    </div>
                  </div>
                </div>
              </div>
            ))}

            <div className="flex gap-6 pt-4">
              <div className="flex w-12 shrink-0 justify-center">
                <ArrowDownCircle className="rounded-full bg-slate-50 text-slate-300" size={24} />
              </div>
              <button className="text-sm font-bold text-slate-500 transition-colors hover:text-slate-900">
                Load earlier ledger blocks...
              </button>
            </div>
          </div>
        </div>
      </div>

      <div className="space-y-4">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <h3 className="flex items-center gap-2 text-lg font-black text-slate-900">
            <FileCheck2 className="text-blue-600" size={20} />
            Audit Trail
          </h3>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
            <input
              type="text"
              placeholder="Search events..."
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-4 text-sm outline-none transition-all focus:ring-2 focus:ring-blue-500/20 sm:w-64"
            />
          </div>
        </div>

        <div className="overflow-hidden rounded-[24px] border border-slate-200 bg-white shadow-sm">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50">
                <th className="px-6 py-4 text-[10px] font-black uppercase tracking-widest text-slate-400">ID</th>
                <th className="px-6 py-4 text-[10px] font-black uppercase tracking-widest text-slate-400">Time</th>
                <th className="px-6 py-4 text-[10px] font-black uppercase tracking-widest text-slate-400">Action</th>
                <th className="px-6 py-4 text-[10px] font-black uppercase tracking-widest text-slate-400">Actor</th>
                <th className="px-6 py-4 text-[10px] font-black uppercase tracking-widest text-slate-400">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {audits.map((audit) => (
                <tr key={audit.audit_id} className="transition-colors hover:bg-slate-50/50">
                  <td className="px-6 py-4 font-mono text-xs text-slate-500">#{audit.audit_id}</td>
                  <td className="px-6 py-4 text-xs font-bold text-slate-700">{formatKST(audit.action_date)}</td>
                  <td className="px-6 py-4">
                    <span
                      className={cn(
                        'rounded border px-2 py-1 text-[10px] font-black uppercase tracking-widest',
                        audit.action_type === 'INSERT'
                          ? 'border-blue-100 bg-blue-50 text-blue-600'
                          : audit.action_type === 'UPDATE'
                            ? 'border-orange-100 bg-orange-50 text-orange-600'
                            : audit.action_type === 'VERIFY'
                              ? 'border-emerald-100 bg-emerald-50 text-emerald-600'
                              : 'border-rose-100 bg-rose-50 text-rose-600',
                      )}
                    >
                      {audit.action_type}
                    </span>
                  </td>
                  <td className="px-6 py-4 text-sm font-bold text-slate-900">{audit.action_by}</td>
                  <td className="px-6 py-4 text-sm text-slate-600">{audit.details}</td>
                </tr>
              ))}
              {audits.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-6 py-10 text-center font-medium text-slate-400">
                    No audit events found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
