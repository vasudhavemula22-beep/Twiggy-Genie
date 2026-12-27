import React from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Sparkles, ShoppingBag, UtensilsCrossed, ClipboardList, User as UserIcon, LogOut, Menu, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const Navbar: React.FC = () => {
  const { user, cart, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = React.useState(false);

  const navItems = [
    { to: '/genie', label: 'Genie Chat', icon: Sparkles },
    { to: '/restaurants', label: 'Restaurants', icon: UtensilsCrossed },
    { to: '/orders', label: 'Orders', icon: ClipboardList },
  ];

  const handleLogout = async () => {
    await logout();
    navigate('/');
  };

  return (
    <header className="sticky top-0 z-40 border-b border-orange-100 bg-cream/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-500 text-white shadow-sm">
            <Sparkles className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <span className="block text-base font-extrabold tracking-tight text-ink">
              Twiggy <span className="text-brand-500">Genie</span>
            </span>
            <span className="block text-[10px] font-medium uppercase tracking-wider text-stone-500">
              MCP Food Ordering
            </span>
          </div>
        </Link>

        <nav className="hidden items-center gap-1 md:flex">
          {navItems.map(({ to, label, icon: Icon }) => {
            const active = location.pathname.startsWith(to);
            return (
              <Link
                key={to}
                to={to}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-semibold transition ${
                  active ? 'bg-brand-100 text-brand-700' : 'text-stone-700 hover:bg-orange-100/70'
                }`}
              >
                <Icon className="h-4 w-4" />
                {label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden items-center gap-2.5 md:flex">
          {user ? (
            <>
              <Link
                to="/cart"
                className="relative inline-flex items-center gap-1.5 rounded-xl border border-orange-200 bg-white px-3 py-2 text-sm font-semibold text-ink hover:bg-brand-50"
              >
                <ShoppingBag className="h-4 w-4 text-brand-500" />
                <span>Cart</span>
                {(cart?.item_count ?? 0) > 0 && (
                  <span className="ml-0.5 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-brand-500 px-1 text-[11px] font-bold text-white">
                    {cart?.item_count}
                  </span>
                )}
              </Link>
              <Link
                to="/profile"
                className="inline-flex items-center gap-1.5 rounded-xl border border-orange-200 bg-white px-3 py-2 text-sm font-semibold text-ink hover:bg-brand-50"
              >
                <UserIcon className="h-4 w-4 text-stone-600" />
                <span className="max-w-[110px] truncate">{user.full_name.split(' ')[0]}</span>
                <span className="rounded-md bg-emerald-50 px-1.5 py-0.5 text-[10px] font-bold uppercase text-emerald-700">
                  {user.profile.diet}
                </span>
              </Link>
              <button onClick={handleLogout} title="Log out" className="rounded-xl p-2 text-stone-500 hover:bg-orange-100 hover:text-ink">
                <LogOut className="h-4 w-4" />
              </button>
            </>
          ) : (
            <>
              <Link to="/login" className="btn-secondary py-2">
                Log in
              </Link>
              <Link to="/register" className="btn-primary py-2">
                Sign up
              </Link>
            </>
          )}
        </div>

        <button className="rounded-xl p-2 text-ink md:hidden" onClick={() => setOpen((v) => !v)}>
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {open && (
        <div className="border-t border-orange-100 bg-white px-4 py-3 md:hidden">
          <div className="flex flex-col gap-1.5">
            {navItems.map(({ to, label, icon: Icon }) => (
              <Link
                key={to}
                to={to}
                onClick={() => setOpen(false)}
                className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-ink hover:bg-brand-50"
              >
                <Icon className="h-4 w-4 text-brand-500" />
                {label}
              </Link>
            ))}
            {user ? (
              <>
                <Link to="/cart" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-ink hover:bg-brand-50">
                  <ShoppingBag className="h-4 w-4 text-brand-500" />
                  Cart ({cart?.item_count ?? 0})
                </Link>
                <Link to="/profile" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold text-ink hover:bg-brand-50">
                  <UserIcon className="h-4 w-4 text-stone-600" />
                  Profile ({user.profile.diet})
                </Link>
                <button onClick={() => { setOpen(false); handleLogout(); }} className="flex items-center gap-2 rounded-xl px-3 py-2 text-left text-sm font-semibold text-red-600 hover:bg-red-50">
                  <LogOut className="h-4 w-4" />
                  Log out
                </button>
              </>
            ) : (
              <div className="mt-2 flex gap-2">
                <Link to="/login" onClick={() => setOpen(false)} className="btn-secondary flex-1">Log in</Link>
                <Link to="/register" onClick={() => setOpen(false)} className="btn-primary flex-1">Sign up</Link>
              </div>
            )}
          </div>
        </div>
      )}
    </header>
  );
};
