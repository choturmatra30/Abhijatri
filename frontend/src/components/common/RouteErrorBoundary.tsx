import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, MapPin, RefreshCw, WifiOff, type LucideIcon } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { useOnlineStatus } from '../../hooks/useNetworkState';
import { Button, buttonVariants } from '@/components/ui/button';

export type RouteFailureKind = 'offline-chunk' | 'stale-chunk' | 'unexpected';

const CHUNK_ERROR_MESSAGE =
  /failed to fetch dynamically imported module|error loading dynamically imported module|importing a module script failed|loading (?:css )?chunk .* failed|unable to preload css/i;

/** Recognises lazy-route / code-split chunk load failures across Chrome, Firefox, Safari and Vite. */
export function isChunkLoadError(error: unknown): boolean {
  if (typeof error !== 'object' || error === null) return false;
  const record = error as { name?: unknown; message?: unknown };
  if (record.name === 'ChunkLoadError') return true;
  return typeof record.message === 'string' && CHUNK_ERROR_MESSAGE.test(record.message);
}

/** Classifies a route-level render or lazy-import failure for bilingual recovery UI. */
export function classifyRouteError(error: unknown, online: boolean): RouteFailureKind {
  if (isChunkLoadError(error)) return online ? 'stale-chunk' : 'offline-chunk';
  return 'unexpected';
}

type BoundaryCoreProps = {
  resetKey: string;
  children: React.ReactNode;
  renderFallback: (error: unknown, reset: () => void) => React.ReactNode;
};

type BoundaryCoreState = {
  error: unknown;
};

/** Class error boundary that resets automatically when the active route changes. */
export class BoundaryCore extends React.Component<BoundaryCoreProps, BoundaryCoreState> {
  state: BoundaryCoreState = { error: null };

  static getDerivedStateFromError(error: unknown): BoundaryCoreState {
    return { error };
  }

  componentDidUpdate(prevProps: BoundaryCoreProps): void {
    if (prevProps.resetKey !== this.props.resetKey && this.state.error !== null) {
      this.setState({ error: null });
    }
  }

  private reset = (): void => {
    this.setState({ error: null });
  };

  render(): React.ReactNode {
    if (this.state.error !== null) {
      return this.props.renderFallback(this.state.error, this.reset);
    }
    return this.props.children;
  }
}

const FAILURE_COPY: Record<
  RouteFailureKind,
  { icon: LucideIcon; iconClass: string; title: [string, string]; body: [string, string] }
> = {
  'offline-chunk': {
    icon: WifiOff,
    iconClass: 'text-amber-700 dark:text-amber-300',
    title: ['এই পাতাটি অফলাইনে পাওয়া যাচ্ছে না', 'This page is not available offline'],
    body: [
      'এই পাতার কোড এখনো এই ডিভাইসে সংরক্ষিত হয়নি। ইন্টারনেট সংযোগ ফিরলে পাতাটি পুনরায় লোড করুন, অথবা সংরক্ষিত কোনো গন্তব্য খুলুন।',
      'This page has not been saved on this device yet. Reload when your connection is back, or open a saved destination.',
    ],
  },
  'stale-chunk': {
    icon: RefreshCw,
    iconClass: 'text-amber-700 dark:text-amber-300',
    title: ['পাতাটি লোড করা যায়নি', 'Could not load this page'],
    body: [
      'সংযোগ বিচ্ছিন্ন হতে পারে বা অ্যাপের নতুন সংস্করণ প্রকাশ হয়েছে। পাতাটি পুনরায় লোড করুন।',
      'Your connection may have dropped, or a new version of the app was published. Reload the page to continue.',
    ],
  },
  unexpected: {
    icon: AlertCircle,
    iconClass: 'text-error-alert dark:text-red-400',
    title: ['কিছু একটা ভুল হয়েছে', 'Something went wrong'],
    body: [
      'এই পাতাটি দেখানোর সময় একটি অপ্রত্যাশিত ত্রুটি ঘটেছে। পাতাটি পুনরায় লোড করে আবার চেষ্টা করুন।',
      'An unexpected error occurred while showing this page. Reload the page to try again.',
    ],
  },
};

const RouteErrorFallback: React.FC<{
  error: unknown;
  onReset: () => void;
  headingTag: 'h1' | 'h2';
  showDestinationsLink: boolean;
}> = ({ error, onReset, headingTag, showDestinationsLink }) => {
  const { t } = useLanguage();
  const online = useOnlineStatus();
  const kind = classifyRouteError(error, online);
  const { icon: Icon, iconClass, title, body } = FAILURE_COPY[kind];
  const Heading = headingTag;

  return (
    <div role="alert" className="tonal-card p-8 flex flex-col items-center gap-3 text-center">
      <Icon size={28} className={iconClass} aria-hidden="true" />
      <Heading className="text-base font-bold font-title text-on-surface dark:text-on-dark">
        {t(...title)}
      </Heading>
      <p className="text-sm font-body text-on-surface dark:text-on-dark max-w-md">{t(...body)}</p>
      <div className="flex flex-wrap items-center justify-center gap-2 mt-1">
        <Button type="button" onClick={() => window.location.reload()}>
          <RefreshCw aria-hidden="true" />
          {t('পুনরায় লোড করুন', 'Reload')}
        </Button>
        {kind === 'offline-chunk' && showDestinationsLink && (
          <Link to="/destinations" className={buttonVariants({ variant: 'outline' })}>
            <MapPin aria-hidden="true" />
            {t('গন্তব্যসমূহ', 'Destinations')}
          </Link>
        )}
        {kind === 'unexpected' && (
          <Button type="button" variant="outline" onClick={onReset}>
            {t('আবার চেষ্টা করুন', 'Try again')}
          </Button>
        )}
      </div>
    </div>
  );
};

/**
 * Catches failed lazy route imports (e.g. offline first-visit chunk failures, Handoff F4) and
 * unexpected route render errors, showing a bilingual recovery screen instead of a blank page.
 */
export const RouteErrorBoundary: React.FC<{
  children: React.ReactNode;
  resetKey: string;
  headingTag?: 'h1' | 'h2';
  showDestinationsLink?: boolean;
}> = ({ children, resetKey, headingTag = 'h1', showDestinationsLink = false }) => (
  <BoundaryCore
    resetKey={resetKey}
    renderFallback={(error, reset) => (
      <RouteErrorFallback
        error={error}
        onReset={reset}
        headingTag={headingTag}
        showDestinationsLink={showDestinationsLink}
      />
    )}
  >
    {children}
  </BoundaryCore>
);
