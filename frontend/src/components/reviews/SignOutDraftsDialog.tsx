import React from 'react';
import { LogOut, Trash2 } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';
import { formatNumber } from '../../utils/format';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog';

/**
 * The sign-out question for a member with unsent review drafts (guideline 6.7). Loaded only when it is
 * needed, so the dialog code stays out of the first download.
 */
const SignOutDraftsDialog: React.FC<{ count: number; ledgerCount?: number; busy: boolean; onCancel: () => void; onChoose: (removeDrafts: boolean) => void }> = ({
  count,
  ledgerCount = 0,
  busy,
  onCancel,
  onChoose,
}) => {
  const { t, language } = useLanguage();
  const n = formatNumber(count, language);
  const ledgerWarning = ledgerCount > 0 && (
    <p role="alert" className="text-sm font-semibold text-error-alert">
      {t(
        `খরচের খাতার ${formatNumber(ledgerCount, language)}টি এন্ট্রি এখনো পাঠানো হয়নি। সাইন আউট করলে এগুলো এই ডিভাইস থেকে মুছে যাবে। আগে খাতার "সিঙ্ক" পাতা থেকে এক্সপোর্ট করে রাখুন।`,
        `${formatNumber(ledgerCount, language)} ledger ${ledgerCount === 1 ? 'entry has' : 'entries have'} not been sent yet. Signing out removes them from this device. Export them first from a ledger's Sync page.`,
      )}
    </p>
  );
  if (count === 0) {
    return (
      <Dialog open onOpenChange={(open) => !open && !busy && onCancel()}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t('না পাঠানো খাতার এন্ট্রি আছে', 'You have unsent ledger entries')}</DialogTitle>
            <DialogDescription>{t('সাইন আউট করলে এই ডিভাইসে রাখা খাতার কপি ও অপেক্ষমাণ এন্ট্রি মুছে যায়।', 'Signing out removes ledger copies and waiting entries from this device.')}</DialogDescription>
            {ledgerWarning}
          </DialogHeader>
          <DialogFooter className="flex-wrap gap-2">
            <Button type="button" disabled={busy} onClick={onCancel}>{t('বাতিল', 'Cancel')}</Button>
            <Button type="button" variant="destructive" disabled={busy} onClick={() => onChoose(false)}>
              <LogOut aria-hidden="true" />
              {t('মুছে সাইন আউট', 'Remove them and sign out')}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    );
  }
  return (
    <Dialog open onOpenChange={(open) => !open && !busy && onCancel()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t(`${n}টি না পাঠানো রিভিউ খসড়া আছে`, `You have ${n} unsent review draft${count === 1 ? '' : 's'}`)}</DialogTitle>
          <DialogDescription>
            {t(
              'রেখে দিলে খসড়াগুলো এই ডিভাইসে থাকবে এবং আবার একই অ্যাকাউন্টে সাইন ইন করলেই দেখা যাবে; অন্য কেউ দেখতে পাবে না। মুছে দিলে ফেরানো যাবে না।',
              'If you keep them, they stay on this device and show again only when you sign in to this account; nobody else sees them. Deleting cannot be undone.',
            )}
          </DialogDescription>
          {ledgerWarning}
        </DialogHeader>
        <DialogFooter className="flex-wrap gap-2">
          <Button type="button" variant="outline" disabled={busy} onClick={onCancel}>
            {t('বাতিল', 'Cancel')}
          </Button>
          <Button type="button" variant="destructive" disabled={busy} onClick={() => onChoose(true)}>
            <Trash2 aria-hidden="true" />
            {t('খসড়া মুছে সাইন আউট', 'Delete drafts and sign out')}
          </Button>
          <Button type="button" disabled={busy} onClick={() => onChoose(false)}>
            <LogOut aria-hidden="true" />
            {t('খসড়া রেখে সাইন আউট', 'Keep drafts and sign out')}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default SignOutDraftsDialog;
