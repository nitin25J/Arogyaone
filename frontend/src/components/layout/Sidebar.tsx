import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  ArrowLeftRight,
  CheckSquare,
  FileText,
  Home,
  IndianRupee,
  Search,
  Settings,
  Sparkles,
  Wallet,
} from 'lucide-react';
import { useWorkspace } from '../../context/WorkspaceContext';

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: number;
}

interface SidebarProps {
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export const Sidebar: React.FC<SidebarProps> = ({
  collapsed,
  mobileOpen,
  onCloseMobile,
}) => {
  const { preferences, compareIds, cartItems, health, metadata } = useWorkspace();
  const stateLabel = metadata?.coverage.hospital_states?.length
    ? metadata.coverage.hospital_states.join(', ')
    : 'Regional catalogue';

  const groups: { caption: string; items: NavItem[] }[] = [
    {
      caption: 'WORKSPACE',
      items: [
        { to: '/', label: 'Overview', icon: Home },
        { to: '/find', label: 'Find healthcare', icon: Search },
        {
          to: '/compare',
          label: 'Compare providers',
          icon: ArrowLeftRight,
          badge: compareIds.length || undefined,
        },
      ],
    },
    {
      caption: 'PLAN & MANAGE',
      items: [
        {
          to: '/estimator',
          label: 'Cost estimator',
          icon: IndianRupee,
          badge: cartItems.length || undefined,
        },
        { to: '/budget', label: 'Budget planner', icon: Wallet },
        { to: '/plans', label: 'My care plans', icon: CheckSquare },
      ],
    },
    {
      caption: 'SUPPORT',
      items: [
        { to: '/reports', label: 'Medical reports', icon: FileText },
        { to: '/assistant', label: 'Care assistant', icon: Sparkles },
        { to: '/profile', label: 'Preferences & privacy', icon: Settings },
      ],
    },
  ];

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-[#122b38]/35 md:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 bg-white border-r border-[#e1e9ec] px-3.5 py-5 flex flex-col transition-all duration-200 ${
          collapsed ? 'md:w-[78px]' : 'md:w-[252px]'
        } w-[252px] ${
          mobileOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full md:translate-x-0'
        }`}
      >
        <NavLink
          to="/"
          onClick={onCloseMobile}
          className="flex items-center gap-2.5 px-1.5 pb-5 text-[#172b3a] no-underline"
        >
          <span className="w-[34px] h-[34px] grid grid-cols-2 gap-[3px] -rotate-9 shrink-0">
            <i className="bg-[#1673b9] rounded-[5px] block" />
            <i className="bg-[#10a6a3] rounded-[5px] block" />
            <i className="bg-[#27c9c1] rounded-[5px] block" />
            <i className="bg-[#c5ece8] rounded-[5px] block" />
          </span>
          {!collapsed && (
            <span className="font-extrabold text-[21px] tracking-[-1.2px] whitespace-nowrap">
              arogya<em className="not-italic text-[#10a6a3]">one</em>
            </span>
          )}
        </NavLink>

        <div
          className={`flex items-center gap-2.5 bg-[#f3f8f9] border border-[#e7eff0] rounded-[11px] p-2.5 mb-5 ${
            collapsed ? 'md:justify-center md:px-2' : ''
          }`}
        >
          <span className="w-[34px] h-[34px] rounded-[10px] bg-gradient-to-br from-[#e3f3f8] to-[#d9f1ee] grid place-items-center text-[#1673b9] font-extrabold text-xs shrink-0">
            G
          </span>
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <b className="block text-[11px] text-[#172b3a] truncate">
                Anonymous workspace
              </b>
              <small className="block text-[10px] text-[#8b999d] truncate">
                {preferences?.district ?? 'District not set'} · Personal care view
              </small>
            </div>
          )}
          <i
            title={health?.database === 'connected' ? 'API Connected' : 'API Status'}
            className={`w-2 h-2 rounded-full shrink-0 ${
              health?.database === 'connected' ? 'bg-[#18aa8a]' : 'bg-amber-400'
            }`}
          />
        </div>

        <nav className="flex-1 overflow-y-auto space-y-5 pr-0.5">
          {groups.map((group) => (
            <div key={group.caption}>
              {!collapsed && (
                <span className="block text-[#a1adb1] text-[9px] font-extrabold tracking-[1.6px] px-2.5 pb-2">
                  {group.caption}
                </span>
              )}
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      onClick={onCloseMobile}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) =>
                        `w-full rounded-[9px] flex items-center gap-3 px-2.5 py-2.5 text-xs font-semibold transition no-underline ${
                          collapsed ? 'md:justify-center' : ''
                        } ${
                          isActive
                            ? 'bg-[#eaf5f8] text-[#0c5f9f] font-bold'
                            : 'text-[#4f6872] hover:bg-[#f5f8fa] hover:text-[#1673b9]'
                        }`
                      }
                    >
                      <Icon className="w-4 h-4 shrink-0" />
                      {!collapsed && (
                        <span className="flex-1 truncate">{item.label}</span>
                      )}
                      {!collapsed && item.badge !== undefined && (
                        <span className="rounded-full bg-[#1673b9] text-white text-[10px] font-extrabold px-1.5 py-0.5 leading-none">
                          {item.badge}
                        </span>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {!collapsed && (
          <div className="pt-4 mt-4 border-t border-[#edf1f2]">
            <div className="bg-[#f7fafb] border border-[#e7eff0] rounded-[10px] p-3 text-[10px] text-[#75858c] leading-relaxed">
              <b className="block text-[#172b3a] mb-0.5">Clarity comes first</b>
              Reference prices are not provider quotations. Confirm details directly
              with the provider.
            </div>
            <div className="flex justify-between items-center text-[9px] text-[#a2adb0] mt-2.5 px-1">
              <span>© 2026 Arogyaone</span>
              <span>{stateLabel}</span>
            </div>
          </div>
        )}
      </aside>
    </>
  );
};
