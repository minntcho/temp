'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { 
  LayoutDashboard, 
  Settings, 
  CheckSquare, 
  Globe, 
  Database, 
  PenTool, 
  FileText, 
  LogOut, 
  User as UserIcon, 
  Menu, 
  X,
  ChevronRight,
  Zap,
  Bot,
  FileSignature,
  LayoutGrid,
  ClipboardCheck,
  Radar
} from 'lucide-react';
import { cn } from '@/lib/utils';
import { useAuth } from '@/components/auth/AuthProvider';

interface MenuItem {
  title: string;
  path: string;
  icon: React.ElementType;
  allowedTiers: number[];
  badge?: number;
}

interface MenuSection {
  title: string;
  items: MenuItem[];
}

export default function Sidebar() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [isOpen, setIsOpen] = useState(false);

  if (!user) return null;

  const toggleSidebar = () => setIsOpen(!isOpen);

  const getTierName = (tier: number) => {
    if (tier === 0) return 'Buyer Admin';
    if (tier === 1) return 'Tier 1 Integrator';
    if (tier === 2) return 'Tier 2 Supplier';
    return 'Auditor';
  };

  // ?곗뼱蹂??뱀뀡 援ъ꽦 ?뺤쓽
  const getMenuSections = (): MenuSection[] => {
    const sections: MenuSection[] = [];

    if (user.tier_level === 0) {
      sections.push({
        title: 'Main Management',
        items: [
          { title: 'Dashboard', path: '/console/dashboard', icon: LayoutDashboard, allowedTiers: [0] },
          { title: 'Approval Queue', path: '/console/approvals', icon: CheckSquare, allowedTiers: [0], badge: 5 },
          { title: 'AI / RFI Desk', path: '/console/ai-rfi', icon: Bot, allowedTiers: [0] },
          { title: 'Supply Chain', path: '/console/supply-chain', icon: Globe, allowedTiers: [0] },
          { title: 'Governance Ledger', path: '/console/ledger', icon: Database, allowedTiers: [0] },
          { title: 'Compliance Export', path: '/console/compliance', icon: FileSignature, allowedTiers: [0] },
        ]
      });
    } else if (user.tier_level === 1) {
      sections.push({
        title: 'My Workspace',
        items: [
          { title: 'Dashboard', path: '/console/dashboard', icon: LayoutDashboard, allowedTiers: [1] },
          { title: 'PCF Data Entry', path: '/console/data-entry', icon: PenTool, allowedTiers: [1] },
          { title: 'My Submissions', path: '/console/my-submissions', icon: FileText, allowedTiers: [1] },
        ]
      });
      sections.push({
        title: 'Sub-Supply Chain',
        items: [
          { title: 'Approval Queue', path: '/console/approvals', icon: ClipboardCheck, allowedTiers: [1], badge: 2 },
          { title: 'AI / RFI Desk', path: '/console/ai-rfi', icon: Radar, allowedTiers: [1] },
          { title: 'Supply Chain', path: '/console/supply-chain', icon: Globe, allowedTiers: [1] },
        ]
      });
    } else {
      sections.push({
        title: 'My Workspace',
        items: [
          { title: 'Dashboard', path: '/console/dashboard', icon: LayoutDashboard, allowedTiers: [2] },
          { title: 'PCF Data Entry', path: '/console/data-entry', icon: PenTool, allowedTiers: [2] },
          { title: 'My Submissions', path: '/console/my-submissions', icon: FileText, allowedTiers: [2] },
        ]
      });
    }

    // ?쒖뒪??怨듯넻 ?뱀뀡
    sections.push({
      title: 'System',
      items: [
        { title: 'Settings', path: '/console/settings', icon: Settings, allowedTiers: [0, 1, 2] },
      ]
    });

    return sections;
  };

  const sections = getMenuSections();

  return (
    <>
      {/* 紐⑤컮???꾨쾭嫄?踰꾪듉 */}
      <div className="lg:hidden fixed top-4 left-4 z-50">
        <button
          onClick={toggleSidebar}
          className="p-2 rounded-lg bg-slate-900 text-white shadow-lg focus:outline-none"
        >
          {isOpen ? <X size={20} /> : <Menu size={20} />}
        </button>
      </div>

      {/* 紐⑤컮???ㅻ쾭?덉씠 */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-black/50 z-40 lg:hidden backdrop-blur-sm"
          onClick={toggleSidebar}
        />
      )}

      {/* ?ъ씠?쒕컮 蹂몄껜 */}
      <aside className={cn(
        "fixed top-0 left-0 z-40 h-screen w-72 transition-transform duration-300 ease-in-out bg-slate-950 border-r border-slate-900 flex flex-col shadow-2xl",
        isOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
      )}>
        
        {/* ?쒕퉬??濡쒓퀬 ?곸뿭 */}
        <div className="px-8 py-10 flex items-center gap-3">
          <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center shadow-lg shadow-blue-900/20">
            <Zap size={16} className="text-white fill-white" />
          </div>
          <div>
            <h1 className="text-white font-black text-xl tracking-tighter">L-Energy</h1>
            <p className="text-[10px] text-slate-500 font-bold uppercase tracking-[0.2em]">PCF Governance</p>
          </div>
        </div>

        {/* 硫붾돱 由ъ뒪??(?뱀뀡蹂??뚮뜑留? */}
        <nav className="flex-1 px-4 space-y-8 overflow-y-auto custom-scrollbar pt-2">
          {sections.map((section, idx) => (
            <div key={idx} className="space-y-1">
              <div className="px-4 text-[10px] font-black text-slate-600 uppercase tracking-[0.2em] mb-3 flex items-center gap-2">
                <div className="w-1 h-1 bg-slate-700 rounded-full" />
                {section.title}
              </div>
              <div className="space-y-1">
                {section.items.map((item) => {
                  const isActive = pathname === item.path;
                  const Icon = item.icon;

                  return (
                    <Link
                      key={item.path}
                      href={item.path}
                      onClick={() => setIsOpen(false)}
                      className={cn(
                        "group flex items-center justify-between px-4 py-3 rounded-xl transition-all duration-200 relative",
                        isActive 
                          ? "bg-blue-600/10 text-blue-400" 
                          : "text-slate-500 hover:bg-slate-900/50 hover:text-slate-200"
                      )}
                    >
                      <div className="flex items-center gap-3.5">
                        <Icon size={18} className={cn(
                          "transition-colors",
                          isActive ? "text-blue-500" : "text-slate-600 group-hover:text-slate-400"
                        )} />
                        <span className="text-[13px] font-bold tracking-tight">{item.title}</span>
                      </div>

                      {item.badge && (
                        <span className="bg-blue-600 text-white text-[9px] font-black px-1.5 py-0.5 rounded-md shadow-sm min-w-[18px] text-center">
                          {item.badge}
                        </span>
                      )}

                      {isActive && (
                        <div className="absolute left-0 w-1 h-5 bg-blue-500 rounded-r-full shadow-[0_0_10px_rgba(59,130,246,0.5)]" />
                      )}
                      
                      {!isActive && (
                        <ChevronRight size={14} className="opacity-0 group-hover:opacity-100 transition-opacity text-slate-700" />
                      )}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* ?섎떒 ?ъ슜???꾨줈??諛?濡쒓렇?꾩썐 */}
        <div className="p-4 mt-auto border-t border-slate-900 bg-slate-950/80 backdrop-blur-md">
          <div className="flex items-center gap-3 p-3 bg-slate-900/40 rounded-2xl border border-slate-900 mb-3">
            <div className="w-9 h-9 rounded-xl bg-slate-800 flex items-center justify-center text-slate-500 border border-slate-700/50">
              <UserIcon size={18} />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-[12px] font-bold text-slate-200 truncate">{user.email}</p>
              <div className="flex items-center gap-1.5 mt-0.5">
                <span className="w-1 h-1 rounded-full bg-blue-500 animate-pulse" />
                <p className="text-[9px] font-black text-slate-600 uppercase tracking-tighter">
                  {getTierName(user.tier_level)}
                </p>
              </div>
            </div>
          </div>
          
          <button 
            onClick={logout}
            className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl text-slate-500 hover:text-red-400 hover:bg-red-400/5 transition-all font-black text-[10px] uppercase tracking-[0.2em] border border-transparent hover:border-red-400/10"
          >
            <LogOut size={14} />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>
    </>
  );
}

