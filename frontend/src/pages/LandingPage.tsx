import React from 'react';
import { Link } from 'react-router-dom';
import { Sparkles, ShieldCheck, Cpu, Clock, UtensilsCrossed, Mic, Users, ArrowRight } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const LandingPage: React.FC = () => {
  const { user } = useAuth();

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:py-16">
      <div className="grid items-center gap-10 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-orange-200 bg-white px-3.5 py-1.5 text-xs font-bold text-brand-700 shadow-sm">
            <Cpu className="h-3.5 w-3.5" />
            Built on Streamable HTTP MCP · /mcp
          </div>
          <h1 className="text-4xl font-extrabold tracking-tight text-ink sm:text-5xl lg:text-6xl">
            Order food from <span className="text-brand-500">any AI assistant</span>, safely every time.
          </h1>
          <p className="mt-5 max-w-2xl text-base leading-relaxed text-stone-600 sm:text-lg">
            Ask Twiggy Genie in plain English or Hinglish — <em>&ldquo;spicy veg under ₹300 in 30 mins, no peanuts&rdquo;</em> —
            and let our Gemini agent call the exact same authenticated MCP tools exposed to Claude, Cursor, and MCP Inspector.
          </p>

          <div className="mt-8 flex flex-wrap gap-3">
            <Link to={user ? '/genie' : '/register'} className="btn-primary px-6 py-3 text-base">
              <Sparkles className="h-4 w-4" />
              {user ? 'Open Genie Chat' : 'Get Started Free'}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link to="/restaurants" className="btn-secondary px-6 py-3 text-base">
              <UtensilsCrossed className="h-4 w-4 text-brand-500" />
              Browse 120 Restaurants
            </Link>
          </div>

          <div className="mt-8 flex flex-wrap gap-6 text-sm text-stone-600">
            <div>
              <span className="block text-2xl font-extrabold text-ink">120</span>
              <span>Restaurants · 6 cities</span>
            </div>
            <div>
              <span className="block text-2xl font-extrabold text-ink">3,000</span>
              <span>Verified dishes</span>
            </div>
            <div>
              <span className="block text-2xl font-extrabold text-ink">8</span>
              <span>Typed MCP tools</span>
            </div>
            <div>
              <span className="block text-2xl font-extrabold text-ink">100%</span>
              <span>Code-level guardrails</span>
            </div>
          </div>
        </div>

        <div className="lg:col-span-5">
          <div className="card overflow-hidden border-orange-200 p-5 shadow-lg shadow-orange-200/40">
            <div className="mb-3 flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-brand-600">
                <Sparkles className="h-3.5 w-3.5" /> Live Preview Flow
              </span>
              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold text-emerald-700">
                GUARDRAILS ON
              </span>
            </div>
            <div className="space-y-3 text-sm">
              <div className="ml-auto max-w-[85%] rounded-2xl rounded-tr-sm bg-brand-500 px-3.5 py-2.5 text-white">
                &ldquo;Order something spicy under ₹300, arrives in 30 mins, no peanuts. I&rsquo;m vegetarian.&rdquo;
              </div>
              <div className="space-y-1.5 rounded-xl border border-orange-100 bg-orange-50/60 p-2.5 font-mono text-[11px] text-stone-700">
                <div className="flex justify-between">
                  <span>✓ search_restaurants(city=&quot;Bengaluru&quot;, max_eta=30)</span>
                  <span className="text-emerald-700">ok</span>
                </div>
                <div className="flex justify-between">
                  <span>✓ get_menu(restaurant_id=&quot;R001&quot;, only_safe=true)</span>
                  <span className="text-emerald-700">ok</span>
                </div>
                <div className="flex justify-between">
                  <span>✗ add_to_cart(peanut dish)</span>
                  <span className="text-red-600">BLOCKED</span>
                </div>
                <div className="flex justify-between">
                  <span>✓ preview_order() → conf_***</span>
                  <span className="text-emerald-700">verified</span>
                </div>
              </div>
              <div className="rounded-2xl rounded-tl-sm border border-orange-100 bg-cream px-3.5 py-2.5 text-ink">
                Found a spicy peanut-free veg dish within 26 mins! Ready to place for <strong>₹278</strong> after your <strong>&ldquo;yes&rdquo;</strong>.
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-16 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {[
          {
            icon: ShieldCheck,
            title: 'Hard Backend Guardrails',
            desc: 'Allergens, strict Veg / Jain / Eggetarian diets, closed restaurants, >₹2,000 re-confirmation, and prompt injections enforced in Python code.',
          },
          {
            icon: Cpu,
            title: 'Real Streamable HTTP MCP',
            desc: 'Authenticated /mcp endpoint usable by Claude Desktop, Cursor, MCP Inspector, and our own Genie agent.',
          },
          {
            icon: Clock,
            title: 'Live Order Tracking (SSE)',
            desc: 'Distance-based ETA plus automated PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED simulator.',
          },
          {
            icon: Users,
            title: 'Voice, Hinglish & Group Links',
            desc: 'Browser speech input/output, natural Hinglish ordering, preference memory, and shared group-order links.',
          },
        ].map((f) => (
          <div key={f.title} className="card p-5 transition hover:border-brand-200 hover:shadow-md">
            <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-500">
              <f.icon className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-bold text-ink">{f.title}</h3>
            <p className="mt-1.5 text-xs leading-relaxed text-stone-600">{f.desc}</p>
          </div>
        ))}
      </div>

      <div className="mt-10 card flex flex-wrap items-center justify-between gap-4 bg-ink px-6 py-5 text-white">
        <div className="flex items-center gap-3">
          <Mic className="h-5 w-5 text-brand-400" />
          <p className="text-sm font-medium">
            External evaluator or MCP client? Call <code className="rounded bg-white/10 px-2 py-0.5 text-xs">POST /api/eval/token</code> and connect to <code className="rounded bg-white/10 px-2 py-0.5 text-xs">/mcp</code>.
          </p>
        </div>
        <Link to="/register" className="btn-primary">
          Try Twiggy Genie
        </Link>
      </div>
    </div>
  );
};
