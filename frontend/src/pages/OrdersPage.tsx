import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Clock, FastForward, MapPin, RefreshCw, XCircle } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { OrderStepper } from '../components/OrderStepper';
import { DietDot } from '../components/CartPanel';
import type { Order } from '../types';

export const OrderHistoryPage: React.FC = () => {
  const { latestOrderUpdate } = useAuth();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);

  const load = () => {
    api
      .orders()
      .then((res) => setOrders(res.orders))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    if (!latestOrderUpdate) return;
    setOrders((prev) =>
      prev.some((o) => o.order_id === latestOrderUpdate.order_id)
        ? prev.map((o) => (o.order_id === latestOrderUpdate.order_id ? latestOrderUpdate : o))
        : [latestOrderUpdate, ...prev]
    );
  }, [latestOrderUpdate]);

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-ink">Your Orders</h1>
          <p className="text-sm text-stone-500">Live status updates streamed automatically over SSE.</p>
        </div>
        <button onClick={load} className="btn-secondary text-xs">
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
      </div>

      {loading ? (
        <div className="card h-40 animate-pulse bg-orange-50/50" />
      ) : orders.length === 0 ? (
        <div className="card p-12 text-center">
          <p className="text-base font-bold text-ink">No orders yet</p>
          <p className="mt-1 text-sm text-stone-500">Chat with Genie or browse menus to place your first order.</p>
          <Link to="/genie" className="btn-primary mt-4">Open Genie Chat</Link>
        </div>
      ) : (
        <div className="space-y-4">
          {orders.map((o) => (
            <Link key={o.order_id} to={`/orders/${o.order_id}`} className="card block p-5 transition hover:border-brand-300 hover:shadow-md">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-bold text-stone-400">{o.order_id}</span>
                  <h3 className="text-base font-extrabold text-ink">{o.restaurant_name}</h3>
                  <p className="text-xs text-stone-500">
                    {o.items.map((i) => `${i.quantity}× ${i.name}`).join(', ')}
                  </p>
                </div>
                <div className="text-right">
                  <span className="inline-block rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-bold text-brand-700">
                    {o.status.replace(/_/g, ' ')}
                  </span>
                  <p className="mt-1 text-base font-extrabold text-ink">₹{o.total_amount.toFixed(2)}</p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
};

export const OrderDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { latestOrderUpdate } = useAuth();
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!id) return;
    api
      .order(id)
      .then(setOrder)
      .catch((e) => setError(e.message));
  }, [id]);

  useEffect(() => {
    if (latestOrderUpdate && latestOrderUpdate.order_id === id) {
      setOrder(latestOrderUpdate);
    }
  }, [latestOrderUpdate, id]);

  const handleSimulateNext = async () => {
    if (!order) return;
    setBusy(true);
    try {
      const updated = await api.simulateNext(order.order_id);
      setOrder(updated);
    } finally {
      setBusy(false);
    }
  };

  const handleCancel = async () => {
    if (!order) return;
    if (!window.confirm('Cancel this order?')) return;
    setBusy(true);
    try {
      const updated = await api.cancelOrder(order.order_id, 'Cancelled from web UI');
      setOrder(updated);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  if (error && !order) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-12 text-center">
        <p className="font-bold text-red-600">{error}</p>
        <Link to="/orders" className="btn-secondary mt-4">Back to orders</Link>
      </div>
    );
  }

  if (!order) return <div className="mx-auto max-w-3xl px-4 py-12"><div className="card h-56 animate-pulse" /></div>;

  const isTerminal = order.status === 'DELIVERED' || order.status === 'CANCELLED';

  return (
    <div className="mx-auto max-w-3xl space-y-5 px-4 py-8 sm:px-6">
      <Link to="/orders" className="inline-flex items-center gap-1.5 text-sm font-semibold text-stone-600 hover:text-brand-600">
        <ArrowLeft className="h-4 w-4" /> All orders
      </Link>

      <div className="card space-y-6 p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="font-mono text-xs font-bold text-stone-400">{order.order_id}</span>
            <h1 className="text-2xl font-extrabold text-ink">{order.restaurant_name}</h1>
            <p className="mt-1 inline-flex items-center gap-1 text-xs text-stone-600">
              <MapPin className="h-3.5 w-3.5 text-brand-500" />
              {order.delivery_address}
            </p>
          </div>
          <div className="text-right">
            <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-3 py-1 text-xs font-bold text-brand-700">
              <Clock className="h-3.5 w-3.5" />
              {isTerminal ? order.status : `ETA ~${order.remaining_eta_minutes} mins`}
            </span>
          </div>
        </div>

        <OrderStepper status={order.status} />

        <div className="flex flex-wrap gap-2">
          {!isTerminal && (
            <button onClick={handleSimulateNext} disabled={busy} className="btn-secondary text-xs">
              <FastForward className="h-3.5 w-3.5 text-brand-500" />
              Advance Simulator Stage
            </button>
          )}
          {order.can_cancel && (
            <button onClick={handleCancel} disabled={busy} className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-white px-4 py-2 text-xs font-semibold text-red-600 hover:bg-red-50">
              <XCircle className="h-3.5 w-3.5" />
              Cancel Order
            </button>
          )}
        </div>

        {error && <div className="rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700">{error}</div>}

        <div className="border-t border-orange-100 pt-4">
          <h3 className="mb-3 text-sm font-bold text-ink">Items Ordered</h3>
          <div className="space-y-2 text-sm">
            {order.items.map((item) => (
              <div key={item.dish_id} className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <DietDot vegType={item.veg_type} jain={item.jain_friendly} />
                  <span>{item.quantity}× {item.name}</span>
                </div>
                <span className="font-bold">₹{item.line_total.toFixed(2)}</span>
              </div>
            ))}
          </div>
          <div className="mt-4 space-y-1 border-t border-orange-100 pt-3 text-xs text-stone-600">
            <div className="flex justify-between"><span>Subtotal</span><span>₹{order.subtotal.toFixed(2)}</span></div>
            <div className="flex justify-between"><span>Delivery fee</span><span>₹{order.delivery_fee.toFixed(2)}</span></div>
            <div className="flex justify-between"><span>Packaging</span><span>₹{order.packaging_fee.toFixed(2)}</span></div>
            <div className="flex justify-between"><span>GST</span><span>₹{order.tax_amount.toFixed(2)}</span></div>
            <div className="flex justify-between pt-2 text-sm font-extrabold text-ink"><span>Total Paid</span><span>₹{order.total_amount.toFixed(2)}</span></div>
          </div>
        </div>

        <div className="border-t border-orange-100 pt-4">
          <h3 className="mb-2 text-sm font-bold text-ink">Lifecycle Timeline</h3>
          <ul className="space-y-2 text-xs">
            {order.status_history.map((h, i) => (
              <li key={i} className="flex items-start justify-between gap-2 rounded-lg bg-cream px-3 py-2">
                <span><strong className="text-ink">{h.status}</strong> — {h.note}</span>
                <span className="shrink-0 font-mono text-[10px] text-stone-400">
                  {new Date(h.changed_at).toLocaleTimeString()}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};
