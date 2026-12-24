import React from 'react';
import { ReceiptText } from 'lucide-react';
import { ReceiptStatusPanel } from '../components/reviews/ReceiptStatusPanel';
import { RemovalRequestForm } from '../components/reviews/RemovalRequestForm';
import { PageHeader, REVIEW_WRITE_PATH, SwitchLink } from './ReviewsPage';

/** Checking, withdrawing or asking to remove an existing guest review with its receipt. */
export const ReviewReceiptPage: React.FC = () => (
  <div className="flex flex-col gap-6 pb-12 max-w-3xl">
    <PageHeader
      icon={ReceiptText}
      eyebrow={['রিসিপ্ট দিয়ে দেখুন', 'Check with receipt']}
      title={['আপনার রিভিউয়ের অবস্থা', 'Your review status']}
      summary={[
        'রিভিউ জমার সময় পাওয়া রিসিপ্ট দিয়ে অবস্থা দেখুন, প্রত্যাহার করুন বা সরানোর অনুরোধ করুন।',
        'Use the receipt you got when you submitted to check the status, withdraw the review or ask for removal.',
      ]}
    />
    <ReceiptStatusPanel />
    <RemovalRequestForm />
    <SwitchLink to={REVIEW_WRITE_PATH} text={['নতুন রিভিউ লিখুন', 'Write a new review']} />
  </div>
);
