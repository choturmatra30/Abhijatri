import React, { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Loader2, RefreshCw } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useOnlineStatus } from '../../hooks/useNetworkState';
import { retryShellInstall, type ShellState } from '../../offline/appShellReady';
import { Button } from '@/components/ui/button';
import { SHELL_TEXT } from './packText';

/**
 * #303: shown with saved packs while the app itself cannot reopen without internet yet. Installing says to stay
 * connected; a failed install offers Try again; when the install finishes during this visit, it says so (the
 * status region stays mounted, so screen readers hear it).
 */
export const ShellReadyNotice: React.FC<{ shell: ShellState; className?: string }> = ({ shell, className = '' }) => {
  const { t } = useLanguage();
  const online = useOnlineStatus();
  const [waited, setWaited] = useState(shell !== 'ready');
  useEffect(() => { if (shell === 'installing' || shell === 'failed') setWaited(true); }, [shell]);

  if (shell === 'failed') {
    return (
      <div role="alert" className={`flex flex-col items-start gap-2 text-sm text-foreground ${className}`}>
        <p className="flex items-start gap-2">
          <AlertTriangle size={16} className="shrink-0 mt-0.5 text-amber-700 dark:text-amber-300" aria-hidden="true" />
          <span>{t(...(online ? SHELL_TEXT.failedOnline : SHELL_TEXT.failedOffline))}</span>
        </p>
        {online && (
          <Button type="button" size="sm" variant="outline" onClick={() => void retryShellInstall()}>
            <RefreshCw aria-hidden="true" />
            {t('আবার চেষ্টা করুন', 'Try again')}
          </Button>
        )}
      </div>
    );
  }

  const Icon = shell === 'installing' ? Loader2 : shell === 'unsupported' ? AlertTriangle : CheckCircle2;
  const text = shell === 'installing' ? SHELL_TEXT.installing : shell === 'unsupported' ? SHELL_TEXT.unsupported : waited ? SHELL_TEXT.done : null;
  return (
    <div role="status" aria-live="polite" className={text ? `text-sm text-foreground ${className}` : 'sr-only'}>
      {text && (
        <p className="flex items-start gap-2">
          <Icon
            size={16}
            className={`shrink-0 mt-0.5 ${shell === 'unsupported' ? 'text-amber-700 dark:text-amber-300' : 'text-primary'} ${shell === 'installing' ? 'motion-safe:animate-spin' : ''}`}
            aria-hidden="true"
          />
          <span>{t(...text)}</span>
        </p>
      )}
    </div>
  );
};
