import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Check, Copy, Plus, Users } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { DietDot } from '../components/CartPanel';
import type { Dish, GroupOrder } from '../types';

export const GroupOrderPage: React.FC = () => {
  const { code } = useParams<{ code: string }>();
  const { user, setCart } = useAuth();
  const navigate = useNavigate();

  const [group, setGroup] = useState<GroupOrder | null>(null);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [name, setName] = useState(user?.full_name.split(' ')[0] || '');
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    if (!code) return;
    try {
      const g = await api.getGroup(code);
      setGroup(g);
      const m = await api.menu(g.restaurant_id);
      setDishes(m.dishes);
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    load();
  }, [code]);

  const copyLink = () => {
    navigator.clipboard.writeText(window.location.href);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleAdd = async (dishId: string) => {
    if (!code || !name.trim()) {
      setError('Enter your name before adding dishes.');
      return;
    }
    setError(null);
    const updated = await api.addGroupItem(code, name.trim(), dishId, 1);
    setGroup(updated);
  };

  const handleCheckout = async () => {
    if (!code) return;
    setError(null);
    try {
      const cart = await api.checkoutGroup(code);
      setCart(cart);
      navigate('/cart');
    } catch (e: any) {
      setError(e.message);
    }
  };

  if (!group) {
    return <div className="mx-auto max-w-3xl px-4 py-12 text-center text-sm text-stone-500">{error || 'Loading group order...'}</div>;
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <div className="card flex flex-wrap items-center justify-between gap-4 p-6">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase text-brand-600">
            <Users className="h-4 w-4" /> Group Order · {group.share_code}
          </div>
          <h1 className="text-2xl font-extrabold text-ink">{group.title}</h1>
          <p className="text-sm text-stone-500">{group.restaurant_name} ({group.restaurant_city}) · {group.total_items} items · ₹{group.subtotal.toFixed(0)}</p>
        </div>
        <div className="flex gap-2">
          <button onClick={copyLink} className="btn-secondary text-xs">
            {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
            {copied ? 'Link Copied!' : 'Share Link'}
          </button>
          {user && user.id === group.host_user_id && group.total_items > 0 && (
            <button onClick={handleCheckout} className="btn-primary text-xs">
              Import to Cart & Checkout
            </button>
          )}
        </div>
      </div>

      {error && <div className="rounded-xl bg-red-50 px-4 py-3 text-xs font-semibold text-red-700">{error}</div>}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-7">
          <div className="card p-4">
            <label className="mb-1 block text-xs font-bold text-stone-700">Your Name (participant)</label>
            <input className="input-field max-w-xs" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Priya" />
          </div>
          {dishes.slice(0, 12).map((d) => (
            <div key={d.id} className="card flex items-center justify-between gap-3 p-3.5">
              <div>
                <div className="flex items-center gap-2">
                  <DietDot vegType={d.veg_type} jain={d.jain_friendly} />
                  <span className="text-sm font-bold text-ink">{d.name}</span>
                </div>
                <p className="text-xs text-stone-500">₹{d.price.toFixed(0)} · Spice {d.spice_level}/5</p>
              </div>
              <button onClick={() => handleAdd(d.id)} disabled={group.status !== 'OPEN'} className="btn-primary py-1.5 text-xs">
                <Plus className="h-3.5 w-3.5" /> Add
              </button>
            </div>
          ))}
        </div>

        <div className="lg:col-span-5">
          <div className="card p-5">
            <h3 className="mb-3 text-sm font-bold text-ink">Contributions by Participant</h3>
            {group.participants.length === 0 ? (
              <p className="text-xs text-stone-500">No items added yet. Enter your name and add a dish!</p>
            ) : (
              <div className="space-y-4">
                {group.participants.map((p) => (
                  <div key={p.name} className="rounded-xl bg-cream p-3">
                    <div className="mb-1.5 flex justify-between text-xs font-bold text-ink">
                      <span>{p.name}</span>
                      <span>₹{p.participant_total.toFixed(0)}</span>
                    </div>
                    <ul className="space-y-1 text-xs text-stone-600">
                      {p.items.map((it) => (
                        <li key={it.id} className="flex justify-between">
                          <span>{it.quantity}× {it.dish_name}</span>
                          <span>₹{it.line_total.toFixed(0)}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
