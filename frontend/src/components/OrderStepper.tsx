import React from 'react';
import { Check, ChefHat, Bike, PackageCheck, ClipboardCheck, XCircle } from 'lucide-react';

const STEPS = [
  { key: 'PLACED', label: 'Placed', icon: ClipboardCheck },
  { key: 'ACCEPTED', label: 'Accepted', icon: Check },
  { key: 'PREPARING', label: 'Preparing', icon: ChefHat },
  { key: 'OUT_FOR_DELIVERY', label: 'On the Way', icon: Bike },
  { key: 'DELIVERED', label: 'Delivered', icon: PackageCheck },
];

export const OrderStepper: React.FC<{ status: string }> = ({ status }) => {
  if (status === 'CANCELLED') {
    return (
      <div className="flex items-center gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-red-800">
        <XCircle className="h-6 w-6 shrink-0" />
        <div>
          <p className="text-sm font-bold">Order Cancelled</p>
          <p className="text-xs text-red-700">This order was cancelled and will not be prepared.</p>
        </div>
      </div>
    );
  }

  const currentIdx = Math.max(
    0,
    STEPS.findIndex((s) => s.key === status)
  );

  return (
    <div className="flex items-start justify-between gap-1 overflow-x-auto pb-1">
      {STEPS.map((step, idx) => {
        const Icon = step.icon;
        const done = idx <= currentIdx;
        const current = idx === currentIdx;
        return (
          <div key={step.key} className="relative flex flex-1 min-w-[68px] flex-col items-center text-center">
            {idx > 0 && (
              <div
                className={`absolute left-[-50%] right-[50%] top-5 h-0.5 ${
                  idx <= currentIdx ? 'bg-brand-500' : 'bg-stone-200'
                }`}
              />
            )}
            <div
              className={`relative z-10 flex h-10 w-10 items-center justify-center rounded-full border-2 transition ${
                current
                  ? 'border-brand-500 bg-brand-500 text-white shadow-md shadow-brand-500/25'
                  : done
                  ? 'border-brand-500 bg-brand-50 text-brand-600'
                  : 'border-stone-200 bg-white text-stone-400'
              }`}
            >
              <Icon className="h-4 w-4" />
            </div>
            <span className={`mt-2 text-[11px] font-bold ${done ? 'text-ink' : 'text-stone-400'}`}>{step.label}</span>
          </div>
        );
      })}
    </div>
  );
};
