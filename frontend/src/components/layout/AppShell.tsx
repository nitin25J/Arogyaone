import React, { useState } from 'react';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';
import { MobileNav } from './MobileNav';
import { ToastContainer } from '../ui/ToastContainer';

export const AppShell: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const handleToggleSidebar = () => {
    if (window.innerWidth < 768) {
      setMobileOpen((v) => !v);
    } else {
      setCollapsed((v) => !v);
    }
  };

  return (
    <div className="min-h-screen bg-[#f5f8fa] text-[#172b3a]">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />
      <div
        className={`min-h-screen flex flex-col transition-all duration-200 ${
          collapsed ? 'md:ml-[78px]' : 'md:ml-[252px]'
        }`}
      >
        <Topbar onToggleSidebar={handleToggleSidebar} />
        <main className="flex-1 w-full max-w-[1440px] mx-auto px-4 sm:px-8 pt-7 pb-24 md:pb-14">
          {children}
        </main>
      </div>
      <MobileNav />
      <ToastContainer />
    </div>
  );
};
