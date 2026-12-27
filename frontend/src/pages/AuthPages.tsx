import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];
const ALLERGENS = ['peanut', 'tree_nut', 'dairy', 'gluten', 'soy', 'egg', 'shellfish'];

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      navigate('/genie');
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[75vh] max-w-md items-center px-4 py-12">
      <div className="card w-full p-7">
        <div className="mb-5 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-brand-500 text-white">
            <Sparkles className="h-5 w-5" />
          </div>
          <h1 className="text-2xl font-extrabold text-ink">Welcome back</h1>
          <p className="mt-1 text-sm text-stone-500">Log in to order safely with Twiggy Genie.</p>
        </div>

        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-bold text-stone-700">Email</label>
            <input type="email" required className="input-field" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
          </div>
          <div>
            <label className="mb-1 block text-xs font-bold text-stone-700">Password</label>
            <input type="password" required className="input-field" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
          </div>
          {error && <div className="rounded-xl bg-red-50 px-3 py-2 text-xs font-medium text-red-700">{error}</div>}
          <button type="submit" disabled={busy} className="btn-primary w-full py-3">
            {busy ? 'Signing in...' : 'Log in'}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-stone-500">
          New to Twiggy Genie?{' '}
          <Link to="/register" className="font-bold text-brand-600 hover:underline">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
};

export const RegisterPage: React.FC = () => {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [city, setCity] = useState('Bengaluru');
  const [diet, setDiet] = useState('veg');
  const [budget, setBudget] = useState(500);
  const [allergens, setAllergens] = useState<string[]>([]);
  const [addressLine1, setAddressLine1] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) => (prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]));
  };

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register({
        full_name: fullName,
        email,
        password,
        city,
        diet,
        allergens,
        default_budget: Number(budget) || 500,
        address_line1: addressLine1 || undefined,
      });
      navigate('/genie');
    } catch (err: any) {
      setError(err.message || 'Sign-up failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-xl px-4 py-10">
      <div className="card p-7">
        <h1 className="text-2xl font-extrabold text-ink">Create your Twiggy Genie account</h1>
        <p className="mt-1 text-sm text-stone-500">
          Your diet and allergen profile is enforced in backend code on every single order.
        </p>

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-bold text-stone-700">Full name</label>
              <input required className="input-field" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Aarav Sharma" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-stone-700">Email</label>
              <input type="email" required className="input-field" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="aarav@example.com" />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-bold text-stone-700">Password (min 6 chars)</label>
              <input type="password" required minLength={6} className="input-field" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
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

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-bold text-stone-700">Diet preference</label>
              <select className="input-field" value={diet} onChange={(e) => setDiet(e.target.value)}>
                <option value="veg">Vegetarian (veg only)</option>
                <option value="jain">Jain (strict Jain-friendly)</option>
                <option value="eggetarian">Eggetarian (veg + egg)</option>
                <option value="nonveg">Non-Vegetarian (all)</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-bold text-stone-700">Default budget (₹)</label>
              <input type="number" min={50} max={50000} className="input-field" value={budget} onChange={(e) => setBudget(Number(e.target.value))} />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-bold text-stone-700">Allergens to strictly block</label>
            <div className="flex flex-wrap gap-2">
              {ALLERGENS.map((a) => {
                const active = allergens.includes(a);
                return (
                  <button
                    type="button"
                    key={a}
                    onClick={() => toggleAllergen(a)}
                    className={`rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
                      active ? 'border-red-400 bg-red-50 text-red-700' : 'border-orange-200 bg-white text-stone-600 hover:bg-orange-50'
                    }`}
                  >
                    {active ? '✕ ' : ''}{a.replace('_', ' ')}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-bold text-stone-700">Delivery address (optional)</label>
            <input className="input-field" value={addressLine1} onChange={(e) => setAddressLine1(e.target.value)} placeholder="12 MG Road, Indiranagar" />
          </div>

          {error && <div className="rounded-xl bg-red-50 px-3 py-2 text-xs font-medium text-red-700">{error}</div>}
          <button type="submit" disabled={busy} className="btn-primary w-full py-3">
            {busy ? 'Creating account...' : 'Create Account & Launch Genie'}
          </button>
        </form>

        <p className="mt-5 text-center text-xs text-stone-500">
          Already have an account?{' '}
          <Link to="/login" className="font-bold text-brand-600 hover:underline">
            Log in
          </Link>
        </p>
      </div>
    </div>
  );
};
