import React, { useEffect, useState } from 'react';
import { Check, Copy, Heart, MapPin, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import type { PreferencesSummary } from '../types';

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];
const ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'soy', 'egg', 'shellfish'];

export const ProfilePage: React.FC = () => {
  const { user, token, refreshUser } = useAuth();
  const [diet, setDiet] = useState(user?.profile.diet || 'veg');
  const [city, setCity] = useState(user?.profile.city || 'Bengaluru');
  const [budget, setBudget] = useState(user?.profile.default_budget || 500);
  const [allergens, setAllergens] = useState<string[]>(user?.profile.allergens || []);
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  const [prefs, setPrefs] = useState<PreferencesSummary | null>(null);
  const [newLine1, setNewLine1] = useState('');
  const [newLabel, setNewLabel] = useState('Work');
  const [newPin, setNewPin] = useState('560001');

  useEffect(() => {
    if (user) {
      setDiet(user.profile.diet);
      setCity(user.profile.city);
      setBudget(user.profile.default_budget);
      setAllergens(user.profile.allergens);
      api.preferences().then(setPrefs).catch(() => {});
    }
  }, [user]);

  if (!user) return null;

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaved(false);
    await api.updateProfile({ diet, city, default_budget: Number(budget), allergens });
    await refreshUser();
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  };

  const handleAddAddr = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newLine1.trim()) return;
    await api.addAddress({ label: newLabel, line1: newLine1, city, pincode: newPin, is_default: true });
    setNewLine1('');
    await refreshUser();
  };

  const copyToken = () => {
    if (!token) return;
    navigator.clipboard.writeText(token);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-2xl font-extrabold text-ink">Profile & Safety Guardrails</h1>
        <p className="text-sm text-stone-500">{user.email} · Strict isolation enabled for your carts, orders, and MCP sessions.</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <form onSubmit={handleSave} className="card space-y-5 p-6 lg:col-span-7">
          <div className="flex items-center gap-2 text-sm font-bold text-ink">
            <ShieldCheck className="h-4 w-4 text-brand-500" /> Dietary & Budget Preferences
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-bold text-stone-700">Diet Mode</label>
              <select className="input-field" value={diet} onChange={(e) => setDiet(e.target.value as any)}>
                <option value="veg">Vegetarian</option>
                <option value="jain">Jain (strict)</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="nonveg">Non-Vegetarian</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-stone-700">City</label>
              <select className="input-field" value={city} onChange={(e) => setCity(e.target.value)}>
                {CITIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-stone-700">Default Budget (₹)</label>
            <input type="number" min={50} max={50000} className="input-field max-w-xs" value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
            <p className="mt-1 text-[11px] text-stone-500">Orders above ₹2,000 always trigger a mandatory second confirmation.</p>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-bold text-stone-700">Blocked Allergens</label>
            <div className="flex flex-wrap gap-2">
              {ALLERGENS.map((a) => {
                const active = allergens.includes(a);
                return (
                  <button
                    type="button"
                    key={a}
                    onClick={() => toggleAllergen(a)}
                    className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                      active ? 'border-red-400 bg-red-50 text-red-700' : 'border-orange-200 bg-white text-stone-600'
                    }`}
                  >
                    {active ? '✕ ' : ''}{a.replace('_', ' ')}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button type="submit" className="btn-primary">Save Preferences</button>
            {saved && (
              <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-700">
                <Check className="h-4 w-4" /> Saved!
              </span>
            )}
          </div>
        </form>

        <div className="space-y-6 lg:col-span-5">
          <div className="card p-5">
            <div className="mb-2 flex items-center gap-2 text-sm font-bold text-ink">
              <Heart className="h-4 w-4 text-brand-500" /> Preference Memory
            </div>
            {prefs?.has_history ? (
              <div className="space-y-2 text-xs text-stone-600">
                <p className="rounded-lg bg-brand-50 px-3 py-2 font-semibold text-brand-800">{prefs.usual_order_summary}</p>
                <p className="font-bold text-ink">Top restaurants:</p>
                <ul className="space-y-1">
                  {prefs.top_restaurants.map((r) => (
                    <li key={r.restaurant_id} className="flex justify-between">
                      <span>{r.name}</span>
                      <span className="font-semibold">{r.count}×</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="text-xs text-stone-500">Place your first order to unlock &ldquo;order my usual&rdquo; memory.</p>
            )}
          </div>

          <div className="card p-5">
            <h3 className="text-sm font-bold text-ink">Connect External MCP Client</h3>
            <p className="mt-1 text-xs text-stone-500">
              Use your Bearer token with Claude Desktop, Cursor, or MCP Inspector at <code className="rounded bg-stone-100 px-1">/mcp</code>.
            </p>
            <button onClick={copyToken} className="btn-secondary mt-3 w-full text-xs">
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Bearer Token Copied!' : 'Copy My MCP Bearer Token'}
            </button>
          </div>
        </div>
      </div>

      <div className="card p-6">
        <div className="mb-3 flex items-center gap-2 text-sm font-bold text-ink">
          <MapPin className="h-4 w-4 text-brand-500" /> Delivery Addresses
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {user.addresses.map((a) => (
            <div key={a.id} className={`rounded-xl border p-3 text-xs ${a.is_default ? 'border-brand-300 bg-brand-50/40' : 'border-orange-100'}`}>
              <div className="flex items-center justify-between font-bold text-ink">
                <span>{a.label}</span>
                {a.is_default && <span className="rounded bg-brand-100 px-1.5 py-0.5 text-[10px] text-brand-700">DEFAULT</span>}
              </div>
              <p className="mt-1 text-stone-600">{a.line1}, {a.city} - {a.pincode}</p>
            </div>
          ))}
        </div>
        <form onSubmit={handleAddAddr} className="mt-4 grid gap-3 sm:grid-cols-12">
          <input className="input-field sm:col-span-2" value={newLabel} onChange={(e) => setNewLabel(e.target.value)} placeholder="Label" />
          <input className="input-field sm:col-span-6" value={newLine1} onChange={(e) => setNewLine1(e.target.value)} placeholder="Street address line" />
          <input className="input-field sm:col-span-2" value={newPin} onChange={(e) => setNewPin(e.target.value)} placeholder="Pincode" />
          <button type="submit" className="btn-secondary sm:col-span-2">Add</button>
        </form>
      </div>
    </div>
  );
};
