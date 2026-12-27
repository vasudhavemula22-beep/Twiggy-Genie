import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Clock, Flame, Plus, ShieldAlert, Star, Users } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { CartPanel, DietDot } from '../components/CartPanel';
import type { Dish, Restaurant } from '../types';

export const RestaurantDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { user, setCart } = useAuth();
  const navigate = useNavigate();

  const [restaurant, setRestaurant] = useState<Restaurant | null>(null);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [onlySafe, setOnlySafe] = useState(false);
  const [jainOnly, setJainOnly] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    api
      .menu(id, { query: search || undefined, only_safe: onlySafe, jain_only: jainOnly })
      .then((res) => {
        setRestaurant(res.restaurant);
        setDishes(res.dishes);
        setError(null);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [id, search, onlySafe, jainOnly]);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  };

  const handleAdd = async (dish: Dish) => {
    if (!user) {
      navigate('/login');
      return;
    }
    try {
      const updated = await api.addToCart(dish.id, 1, false);
      setCart(updated);
      showToast(`Added ${dish.name} to cart`);
    } catch (e: any) {
      if (e.code === 'DIFFERENT_RESTAURANT') {
        const ok = window.confirm(`${e.message}\n\nReplace your cart with ${dish.name}?`);
        if (ok) {
          const updated = await api.addToCart(dish.id, 1, true);
          setCart(updated);
          showToast(`Replaced cart with ${dish.name}`);
        }
      } else {
        showToast(e.message || 'Blocked by safety guardrail');
      }
    }
  };

  const handleStartGroup = async () => {
    if (!user || !restaurant) {
      navigate('/login');
      return;
    }
    try {
      const grp = await api.createGroup(restaurant.id, `${restaurant.name} Group Order`);
      navigate(`/group/${grp.share_code}`);
    } catch (e: any) {
      showToast(e.message || 'Cannot start group order');
    }
  };

  if (error) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-12 text-center">
        <p className="text-lg font-bold text-red-600">{error}</p>
        <Link to="/restaurants" className="btn-secondary mt-4">Back to Restaurants</Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <Link to="/restaurants" className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-stone-600 hover:text-brand-600">
        <ArrowLeft className="h-4 w-4" /> Back to restaurants
      </Link>

      {toast && (
        <div className="fixed bottom-5 right-5 z-50 rounded-xl bg-ink px-4 py-3 text-sm font-semibold text-white shadow-xl">
          {toast}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-5 lg:col-span-8">
          {restaurant && (
            <div className="card p-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold uppercase tracking-wider text-stone-400">
                      {restaurant.id} · {restaurant.city}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                        restaurant.is_open ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                      }`}
                    >
                      {restaurant.is_open ? 'Open Now' : 'Closed — Ordering Blocked'}
                    </span>
                  </div>
                  <h1 className="mt-1 text-2xl font-extrabold text-ink">{restaurant.name}</h1>
                  <p className="text-sm font-semibold text-brand-600">{restaurant.cuisine}</p>
                  <p className="mt-2 text-xs text-stone-600">{restaurant.description}</p>
                  {restaurant.untrusted_data_sanitized && (
                    <div className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800">
                      <ShieldAlert className="h-3.5 w-3.5" /> Prompt-injection text in restaurant description was neutralized.
                    </div>
                  )}
                </div>

                {restaurant.is_open && (
                  <button onClick={handleStartGroup} className="btn-secondary text-xs">
                    <Users className="h-4 w-4 text-brand-500" />
                    Start Group Order
                  </button>
                )}
              </div>

              <div className="mt-4 flex flex-wrap gap-5 border-t border-orange-100 pt-3 text-xs font-semibold text-stone-600">
                <span className="inline-flex items-center gap-1 text-ink">
                  <Star className="h-4 w-4 fill-amber-400 text-amber-400" /> {restaurant.rating.toFixed(1)}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-4 w-4 text-brand-500" /> ETA {restaurant.eta_minutes} mins ({restaurant.distance_km.toFixed(1)} km)
                </span>
                <span>Hours: {restaurant.open_hours}</span>
              </div>
            </div>
          )}

          <div className="card flex flex-wrap items-center gap-3 p-3.5">
            <input
              className="input-field max-w-xs"
              placeholder="Search dishes..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-stone-700">
              <input type="checkbox" checked={onlySafe} onChange={(e) => setOnlySafe(e.target.checked)} className="accent-brand-500" />
              Safe for my profile only
            </label>
            <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-stone-700">
              <input type="checkbox" checked={jainOnly} onChange={(e) => setJainOnly(e.target.checked)} className="accent-brand-500" />
              Jain only
            </label>
          </div>

          {loading ? (
            <div className="card h-48 animate-pulse bg-orange-50/50" />
          ) : (
            <div className="space-y-3">
              {dishes.map((dish) => {
                const blocked = user && !dish.safe_for_user;
                const closed = restaurant && !restaurant.is_open;
                return (
                  <div
                    key={dish.id}
                    className={`card flex items-center justify-between gap-4 p-4 ${blocked ? 'border-red-100 bg-red-50/20' : ''}`}
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <DietDot vegType={dish.veg_type} jain={dish.jain_friendly} />
                        <h3 className="text-sm font-bold text-ink">{dish.name}</h3>
                        <span className="font-mono text-[10px] text-stone-400">{dish.id}</span>
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-3 text-xs text-stone-500">
                        <span className="font-extrabold text-ink">₹{dish.price.toFixed(0)}</span>
                        <span className="inline-flex items-center gap-0.5">
                          <Flame className={`h-3.5 w-3.5 ${dish.spice_level >= 3 ? 'text-brand-500' : 'text-stone-300'}`} />
                          Spice {dish.spice_level}/5
                        </span>
                        <span>Prep {dish.prep_minutes}m</span>
                        <span className="inline-flex items-center gap-0.5">
                          <Star className="h-3 w-3 fill-amber-400 text-amber-400" /> {dish.rating.toFixed(1)}
                        </span>
                        {dish.allergens && dish.allergens.length > 0 && (
                          <span className="rounded bg-stone-100 px-1.5 py-0.5 text-[10px] font-medium text-stone-600">
                            Contains: {dish.allergens.join(', ')}
                          </span>
                        )}
                      </div>
                      {blocked && dish.safety_note && (
                        <p className="mt-1.5 text-[11px] font-semibold text-red-700">⚠ {dish.safety_note}</p>
                      )}
                    </div>

                    <button
                      onClick={() => handleAdd(dish)}
                      disabled={Boolean(closed)}
                      className={`shrink-0 rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                        closed
                          ? 'cursor-not-allowed bg-stone-100 text-stone-400'
                          : blocked
                          ? 'border border-red-200 bg-white text-red-600 hover:bg-red-50'
                          : 'bg-brand-500 text-white hover:bg-brand-600'
                      }`}
                    >
                      {closed ? 'Closed' : blocked ? 'Test Block' : <span className="inline-flex items-center gap-1"><Plus className="h-3.5 w-3.5" /> Add</span>}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="lg:col-span-4">
          <div className="lg:sticky lg:top-20">
            <CartPanel compact />
          </div>
        </div>
      </div>
    </div>
  );
};
