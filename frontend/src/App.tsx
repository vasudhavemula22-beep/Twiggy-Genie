import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Navbar } from './components/Navbar';
import { LandingPage } from './pages/LandingPage';
import { LoginPage, RegisterPage } from './pages/AuthPages';
import { ProfilePage } from './pages/ProfilePage';
import { RestaurantsPage } from './pages/RestaurantsPage';
import { RestaurantDetailPage } from './pages/RestaurantDetailPage';
import { GenieChatPage } from './pages/GenieChatPage';
import { CartPage } from './pages/CartPage';
import { OrderDetailPage, OrderHistoryPage } from './pages/OrdersPage';
import { GroupOrderPage } from './pages/GroupOrderPage';

const Protected: React.FC<{ children: React.ReactElement }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm font-semibold text-stone-500">
        Loading Twiggy Genie...
      </div>
    );
  }
  return user ? children : <Navigate to="/login" replace />;
};

export const App: React.FC = () => (
  <AuthProvider>
    <BrowserRouter>
      <div className="min-h-screen bg-cream text-ink">
        <Navbar />
        <main className="pb-12">
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/restaurants" element={<RestaurantsPage />} />
            <Route path="/restaurants/:id" element={<RestaurantDetailPage />} />
            <Route path="/group/:code" element={<GroupOrderPage />} />
            <Route path="/genie" element={<Protected><GenieChatPage /></Protected>} />
            <Route path="/cart" element={<Protected><CartPage /></Protected>} />
            <Route path="/profile" element={<Protected><ProfilePage /></Protected>} />
            <Route path="/orders" element={<Protected><OrderHistoryPage /></Protected>} />
            <Route path="/orders/:id" element={<Protected><OrderDetailPage /></Protected>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  </AuthProvider>
);

export default App;
