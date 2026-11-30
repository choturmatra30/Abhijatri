import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { Menu, X, Compass } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { checkBackendHealth } from '../../api/health';
import { PreferenceToggles } from './PreferenceToggles';
import { NotificationBell } from './NotificationBell';
import { UserMenu } from './UserMenu';

interface NavbarProps {
  onToggleSidebar?: () => void;
  isSidebarOpen?: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({ onToggleSidebar, isSidebarOpen }) => {
  const { t } = useLanguage();
  const location = useLocation();
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let mounted = true;
    checkBackendHealth()
      .then((res) => {
        if (mounted) setApiOnline(res.status === 'ok');
      })
      .catch(() => {
        if (mounted) setApiOnline(false);
      });
    return () => { mounted = false; };
  }, [location.pathname]);

  return (
    <header className="sticky top-0 z-30 h-16 w-full bg-background border-b border-border">
      <div className="flex h-full items-center justify-between px-4 sm:px-6 lg:px-8">
        {/* Left: Mobile Toggle & Search */}
        <div className="flex items-center gap-3">
          <button
            onClick={onToggleSidebar}
            className="min-w-[44px] min-h-[44px] flex items-center justify-center rounded-md text-on-surface hover:bg-surface-sage dark:hover:bg-dark-surface-1 lg:hidden transition-colors"
            aria-label={isSidebarOpen ? t('মেনু বন্ধ করুন', 'Close menu') : t('মেনু খুলুন', 'Open menu')}
            aria-expanded={Boolean(isSidebarOpen)}
          >
            {isSidebarOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
          </button>

          {/* Below 380 px the header needs the room for its buttons (user menu added 30 Nov 2026); the sidebar names the app. */}
          <div className="hidden min-[380px]:flex lg:hidden items-center gap-2">
            <Compass className="text-forest-primary dark:text-neon-lime" size={24} aria-hidden="true" />
            {/* Below 420 px the three action buttons need the room; the logo icon stays and the sidebar names the app. */}
            <span className="hidden min-[420px]:inline font-title font-bold text-lg text-forest-primary dark:text-neon-lime">
              অভিযাত্রী
            </span>
          </div>

          {/* Global search returns when it is wired to an API (UI-Architecture U10); the destination list has its own filter. */}
        </div>

        {/* Right: Actions */}
        <div className="flex shrink-0 items-center gap-1.5 sm:gap-3">
          {/* Server state only: not a link any more, the check page is for development (owner, 30 Nov 2026). */}
          <span
            role="status"
            className="flex items-center gap-2 px-3 min-h-[44px] text-xs text-muted-foreground"
            aria-label={
              apiOnline === true
                ? t('সার্ভার চালু আছে', 'Server online')
                : apiOnline === false
                  ? t('সার্ভারে সংযোগ নেই', 'Server unreachable')
                  : t('সার্ভার যাচাই হচ্ছে', 'Checking the server')
            }
          >
            {/* A still dot: the pulsing ring and the icon were decoration (owner's UI checks, 30 Nov 2026). */}
            <span
              className={`inline-flex rounded-full h-2 w-2 shrink-0 ${
                apiOnline === true ? 'bg-primary' : apiOnline === false ? 'bg-error-alert' : 'bg-muted-foreground'
              }`}
            ></span>
            <span className="text-[11px] font-medium hidden sm:inline" aria-hidden="true">
              {apiOnline === true
                ? t('সার্ভার চালু', 'Online')
                : apiOnline === false
                  ? t('সংযোগ নেই', 'Offline')
                  : t('যাচাই হচ্ছে', 'Checking')}
            </span>
          </span>

          <NotificationBell />
          <PreferenceToggles />
          <UserMenu />
        </div>
      </div>
    </header>
  );
};
