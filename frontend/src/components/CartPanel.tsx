import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Clock, Minus, Plus, ShieldCheck, ShoppingBag, Trash2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import type { OrderPreview } from '../types';

export const DietDot: React.FC<{ vegType: string; jain?: boolean }> = ({ vegType, jain }) => {
  const color =
    vegType === 'veg' ? 'border-emerald-600 text-emerald-600' : vegType === 'egg' ? 'border-amber-500 text-amber-500' : 'border-red-600 text-red-600';
  const fill = vegType === 'veg' ? 'bg-emerald-600' : vegType === 'egg' ? 'bg-amber-500' : 'bg-red-600';
  return (
    <span className="inline-flex items-center gap-1">
      <span className={`inline-flex h-4 w-4 items-center justify-center rounded-sm border ${color}`}>
        <span className={`h-2 w-2 rounded-full ${fill}`} />
      </span>
      {jain && (
        <span className="rounded bg-lime-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-lime-800">Jain</span>
      )}
    </span>
  );
};

export const CartPanel: React.FC<{ compact?: boolean }> = ({ compact = false }) => {
  const { cart, setCart } = useAuth();
  const navigate = useNavigate();
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [hvConfirmed, setHvConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleQty = async (dishId: string, qty: number) => {
    setBusy(true);
    setError(null);
    setPreview(null);
    setHvConfirmed(false);
    try {
      const updated = await api.updateCartItem(dishId, qty);
      setCart(updated);
    } catch (e: any) {
      setError(e.message || 'Could not update cart');
    } finally {
      setBusy(false);
    }
  };

  const handleClear = async () => {
    setBusy(true);
    setError(null);
    setPreview(null);
    try {
      const updated = await api.clearCart();
      setCart(updated);
    } finally {
      setBusy(false);
    }
  };

  const handlePreview = async () => {
    setBusy(true);
    setError(null);
    setHvConfirmed(false);
    try {
      const p = await api.previewOrder();
      setPreview(p);
    } catch (e: any) {
      setError(e.message || 'Preview failed');
    } finally {
      setBusy(false);
    }
  };

  const handlePlace = async () => {
    if (!preview) return;
    setBusy(true);
    setError(null);
    try {
      const order = await api.placeOrder(preview.confirmation_id, hvConfirmed);
      setPreview(null);
      setHvConfirmed(false);
      const freshCart = await api.getCart();
      setCart(freshCart);
      navigate(`/orders/${order.order_id}`);
    } catch (e: any) {
      setError(e.message || 'Could not place order');
    } finally {
      setBusy(false);
    }
  };

  if (!cart || cart.items.length === 0) {
    return (
      <div className={`card flex flex-col items-center justify-center text-center ${compact ? 'p-6' : 'p-10'}`}>
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-brand-500">
          <ShoppingBag className="h-6 w-6" />
        </div>
        <h3 className="text-base font-bold text-ink">Your cart is empty</h3>
        <p className="mt-1 max-w-xs text-xs text-stone-500">
          Ask Genie to pick a safe meal for you or browse restaurants to add dishes.
        </p>
      </div>
    );
  }

  return (
    <div className="card overflow-hidden">
      <div className="flex items-center justify-between border-b border-orange-100 bg-brand-50/60 px-4 py-3">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wider text-brand-700">Live Cart</p>
          <h3 className="text-sm font-bold text-ink">{cart.restaurant_name || 'Your Order'}</h3>
        </div>
        <div className="flex items-center gap-2">
          {cart.eta_minutes > 0 && (
            <span className="inline-flex items-center gap-1 rounded-lg bg-white px-2 py-1 text-xs font-semibold text-stone-700 shadow-sm">
              <Clock className="h-3.5 w-3.5 text-brand-500" />
              {cart.eta_minutes}m
            </span>
          )}
          <button onClick={handleClear} disabled={busy} title="Clear cart" className="rounded-lg p-1.5 text-stone-400 hover:bg-white hover:text-red-600">
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="divide-y divide-orange-50 px-4">
        {cart.items.map((item) => (
          <div key={item.dish_id} className="flex items-center justify-between gap-3 py-3">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5">
                <DietDot vegType={item.veg_type} jain={item.jain_friendly} />
                <span className="truncate text-sm font-semibold text-ink">{item.name}</span>
              </div>
              <p className="mt-0.5 text-xs text-stone-500">
                ₹{item.unit_price.toFixed(0)} each · Spice {item.spice_level}/5
              </p>
            </div>
            <div className="flex items-center gap-2">
              <div className="inline-flex items-center rounded-lg border border-orange-200 bg-white">
                <button
                  onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                  disabled={busy}
                  className="px-2 py-1 text-stone-600 hover:text-brand-600"
                >
                  <Minus className="h-3 w-3" />
                </button>
                <span className="min-w-[22px] text-center text-xs font-bold">{item.quantity}</span>
                <button
                  onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                  disabled={busy}
                  className="px-2 py-1 text-stone-600 hover:text-brand-600"
                >
                  <Plus className="h-3 w-3" />
                </button>
              </div>
              <span className="min-w-[54px] text-right text-sm font-bold text-ink">₹{item.line_total.toFixed(0)}</span>
            </div>
          </div>
        ))}
      </div>

      {cart.warnings.length > 0 && (
        <div className="mx-4 mb-3 space-y-1.5">
          {cart.warnings.map((w, i) => (
            <div key={i} className="flex items-start gap-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-900">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {error && (
        <div className="mx-4 mb-3 rounded-xl bg-red-50 px-3 py-2 text-xs font-medium text-red-700">{error}</div>
      )}

      <div className="space-y-1.5 border-t border-orange-100 bg-stone-50/60 px-4 py-3 text-xs text-stone-600">
        <div className="flex justify-between">
          <span>Item subtotal</span>
          <span className="font-semibold text-ink">₹{cart.subtotal.toFixed(2)}</span>
        </div>
        <div className="flex justify-between">
          <span>Delivery fee ({cart.distance_km.toFixed(1)} km)</span>
          <span className="font-semibold text-ink">{cart.delivery_fee === 0 ? 'FREE' : `₹${cart.delivery_fee.toFixed(2)}`}</span>
        </div>
        <div className="flex justify-between">
          <span>Packaging</span>
          <span className="font-semibold text-ink">₹{cart.packaging_fee.toFixed(2)}</span>
        </div>
        <div className="flex justify-between">
          <span>GST (5%)</span>
          <span className="font-semibold text-ink">₹{cart.tax_amount.toFixed(2)}</span>
        </div>
        <div className="flex justify-between border-t border-orange-100 pt-2 text-sm font-extrabold text-ink">
          <span>Grand Total</span>
          <span>₹{cart.total_amount.toFixed(2)}</span>
        </div>
      </div>

      <div className="p-4 pt-2">
        {!preview ? (
          <button onClick={handlePreview} disabled={busy} className="btn-primary w-full">
            <ShieldCheck className="h-4 w-4" />
            {busy ? 'Validating safety...' : 'Preview & Verify Order'}
          </button>
        ) : (
          <div className="space-y-2.5 rounded-xl border border-emerald-200 bg-emerald-50/70 p-3">
            <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-800">
              <ShieldCheck className="h-4 w-4" />
              Safety Verified · Confirmation Ready
            </div>
            <p className="text-[11px] text-emerald-900">
              Delivering to: <span className="font-semibold">{preview.delivery_address}</span>
            </p>
            <p className="truncate font-mono text-[10px] text-stone-500">ID: {preview.confirmation_id}</p>

            {preview.requires_high_value_confirmation && (
              <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-2 text-xs text-amber-900">
                <input
                  type="checkbox"
                  checked={hvConfirmed}
                  onChange={(e) => setHvConfirmed(e.target.checked)}
                  className="mt-0.5 accent-brand-500"
                />
                <span>
                  I explicitly re-confirm placing this high-value order of{' '}
                  <strong>₹{preview.total_amount.toFixed(2)}</strong> (above ₹2,000).
                </span>
              </label>
            )}

            <div className="flex gap-2">
              <button onClick={() => setPreview(null)} disabled={busy} className="btn-secondary flex-1 py-2 text-xs">
                Cancel
              </button>
              <button
                onClick={handlePlace}
                disabled={busy || (preview.requires_high_value_confirmation && !hvConfirmed)}
                className="btn-primary flex-1 py-2 text-xs"
              >
                {busy ? 'Placing...' : `Yes, Place ₹${preview.total_amount.toFixed(0)}`}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
