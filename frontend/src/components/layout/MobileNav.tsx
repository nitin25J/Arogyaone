import React from 'react';
import { NavLink } from 'react-router-dom';
import { CheckSquare, Home, IndianRupee, Search, Sparkles } from 'lucide-react';

const MOBILE_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/find', label: 'Find', icon: Search },
  { to: '/estimator', label: 'Costs', icon: IndianRupee },
  { to: '/plans', label: 'Plans', icon: CheckSquare },
  { to: '/assistant', label: 'Ask', icon: Sparkles },
];

export const MobileNav: React.FC = () => {
  return (
    <nav className="md:hidden fixed bottom-0 inset-x-0 z-30 flex justify-around bg-white/95 backdrop-blur-md border-t border-[#e1e9ec] py-1.5 px-1">
      {MOBILE_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.to === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 text-[10px] py-1 px-2 rounded-lg no-underline transition ${
                isActive ? 'text-[#1673b9] font-extrabold' : 'text-[#7a8b90] font-medium'
              }`
            }
          >
            <Icon className="w-4 h-4" />
            <span>{item.label}</span>
          </NavLink>
        );
      })}
    </nav>
  );
};
