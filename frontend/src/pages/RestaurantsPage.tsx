import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Clock, Search, ShieldAlert, Star } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import type { Restaurant } from '../types';

export const RestaurantsPage: React.FC = () => {
  const { user } = useAuth();
  const [cities, setCities] = useState<string[]>([]);
  const [cuisines, setCuisines] = useState<string[]>([]);
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loading, setLoading] = useState(true);

  const [city, setCity] = useState(user?.profile.city || '');
  const [cuisine, setCuisine] = useState('');
  const [query, setQuery] = useState('');
  const [maxEta, setMaxEta] = useState('');
  const [minRating, setMinRating] = useState('');
  const [onlyOpen, setOnlyOpen] = useState(false);

  useEffect(() => {
    api.metaCities().then((m) => {
      setCities(m.cities);
      setCuisines(m.cuisines);
    });
  }, []);

  useEffect(() => {
    setLoading(true);
    api
      .restaurants({
        city: city || undefined,
        cuisine: cuisine || undefined,
        query: query || undefined,
        max_eta_minutes: maxEta ? Number(maxEta) : undefined,
        min_rating: minRating ? Number(minRating) : undefined,
        only_open: onlyOpen,
        limit: 60,
      })
      .then((res) => setRestaurants(res.restaurants))
      .finally(() => setLoading(false));
  }, [city, cuisine, query, maxEta, minRating, onlyOpen]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-ink sm:text-3xl">Explore Restaurants</h1>
          <p className="mt-1 text-sm text-stone-500">
            {user
              ? `Filtered safely for ${user.profile.diet}${user.profile.allergens.length ? ` · excluding ${user.profile.allergens.join(', ')}` : ''}`
              : 'Live dataset: 120 restaurants across 6 Indian cities'}
          </p>
        </div>
        <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-bold text-brand-700">
          {restaurants.length} matches
        </span>
      </div>

      <div className="card mb-6 grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-stone-400" />
          <input
            className="input-field pl-9"
            placeholder="Search restaurant or dish..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <select className="input-field" value={city} onChange={(e) => setCity(e.target.value)}>
          <option value="">All cities</option>
          {cities.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select className="input-field" value={cuisine} onChange={(e) => setCuisine(e.target.value)}>
          <option value="">All cuisines</option>
          {cuisines.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
        <select className="input-field" value={maxEta} onChange={(e) => setMaxEta(e.target.value)}>
          <option value="">Any ETA</option>
          <option value="25">Under 25 mins</option>
          <option value="30">Under 30 mins</option>
          <option value="40">Under 40 mins</option>
        </select>
        <div className="flex items-center justify-between gap-2">
          <select className="input-field" value={minRating} onChange={(e) => setMinRating(e.target.value)}>
            <option value="">Any rating</option>
            <option value="4">4.0+</option>
            <option value="4.5">4.5+</option>
          </select>
          <label className="flex shrink-0 cursor-pointer items-center gap-1.5 text-xs font-semibold text-stone-700">
            <input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} className="accent-brand-500" />
            Open
          </label>
        </div>
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="card h-44 animate-pulse bg-orange-50/50" />
          ))}
        </div>
      ) : restaurants.length === 0 ? (
        <div className="card p-12 text-center">
          <p className="text-base font-bold text-ink">No matching restaurants found</p>
          <p className="mt-1 text-sm text-stone-500">Try clearing a filter or increasing your max ETA.</p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {restaurants.map((r) => (
            <Link
              key={r.id}
              to={`/restaurants/${r.id}`}
              className={`card group flex flex-col justify-between p-5 transition hover:border-brand-300 hover:shadow-md ${
                !r.is_open ? 'opacity-75' : ''
              }`}
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-stone-400">
                      {r.id} · {r.city}
                    </span>
                    <h3 className="text-base font-extrabold text-ink group-hover:text-brand-600">{r.name}</h3>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                      r.is_open ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'
                    }`}
                  >
                    {r.is_open ? 'Open' : 'Closed'}
                  </span>
                </div>
                <p className="mt-1 text-xs font-semibold text-brand-600">{r.cuisine}</p>
                <p className="mt-2 line-clamp-2 text-xs text-stone-500">{r.description}</p>
                {r.untrusted_data_sanitized && (
                  <div className="mt-2 inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                    <ShieldAlert className="h-3 w-3" /> Untrusted prompt text filtered
                  </div>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-orange-50 pt-3 text-xs font-semibold text-stone-600">
                <span className="inline-flex items-center gap-1 text-ink">
                  <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                  {r.rating.toFixed(1)}
                </span>
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3.5 w-3.5 text-brand-500" />
                  {r.eta_minutes}m · {r.distance_km.toFixed(1)} km
                </span>
                <span>{r.min_dish_price ? `From ₹${r.min_dish_price.toFixed(0)}` : `₹`.repeat(r.price_band)}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
};
