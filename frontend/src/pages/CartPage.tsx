import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowLeft } from 'lucide-react';
import { CartPanel } from '../components/CartPanel';

export const CartPage: React.FC = () => (
  <div className="mx-auto max-w-2xl px-4 py-8 sm:px-6">
    <Link to="/restaurants" className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-stone-600 hover:text-brand-600">
      <ArrowLeft className="h-4 w-4" /> Continue browsing
    </Link>
    <h1 className="mb-4 text-2xl font-extrabold text-ink">Your Cart & Confirmation</h1>
    <CartPanel />
  </div>
);
