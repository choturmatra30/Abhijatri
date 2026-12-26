/** A member's short name, the same on every tab (#312). The full name shows on hover, or after a tap on a phone. */
import { useState } from 'react';
import type { TourMemberView } from '../../api/tours';
import { useLanguage } from '../../context/LanguageContext';

/** The full name behind a short one, when there is more to say. */
export function fullNameOf(short: string | null, members: readonly Pick<TourMemberView, 'first_name' | 'name'>[]): string | null {
  const full = members.find((member) => member.first_name === short)?.name;
  return full && full !== short ? full : null;
}

export function MemberName({ short, full }: { short: string; full: string | null }) {
  const { t } = useLanguage();
  const [open, setOpen] = useState(false);
  if (!full) return <strong>{short}</strong>;
  return <button type="button" title={full} aria-expanded={open} aria-label={t(`${short}, পুরো নাম দেখুন`, `${short}, show the full name`)} className="font-bold text-start" onClick={() => setOpen(!open)}>
    {short}{open && <span className="font-normal"> · {full}</span>}
  </button>;
}
