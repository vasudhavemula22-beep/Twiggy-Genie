export type DietType = 'veg' | 'jain' | 'eggetarian' | 'nonveg';

export interface Address {
  id: string;
  label: string;
  line1: string;
  city: string;
  pincode: string;
  lat: number;
  lng: number;
  is_default: boolean;
}

export interface UserProfile {
  diet: DietType;
  allergens: string[];
  default_budget: number;
  city: string;
  phone?: string | null;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_eval_user: boolean;
  profile: UserProfile;
  addresses: Address[];
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  untrusted_data_sanitized: boolean;
  has_prompt_injection?: boolean;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  distance_km: number;
  eta_minutes: number;
  matching_dish_count?: number | null;
  min_dish_price?: number | null;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: 'veg' | 'egg' | 'nonveg';
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
  price: number;
  prep_minutes: number;
  rating: number;
  is_available: boolean;
  safe_for_user: boolean;
  diet_ok: boolean;
  allergen_ok: boolean;
  safety_note?: string | null;
  restaurant_name?: string;
}

export interface CartItem {
  item_id: string;
  dish_id: string;
  name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[] | null;
}

export interface Cart {
  cart_id: string | null;
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_is_open: boolean | null;
  items: CartItem[];
  item_count: number;
  subtotal: number;
  delivery_fee: number;
  packaging_fee: number;
  tax_amount: number;
  total_amount: number;
  distance_km: number;
  eta_minutes: number;
  warnings: string[];
  requires_high_value_confirm: boolean;
  exceeds_user_budget: boolean;
  cart_version: number;
}

export interface OrderPreview {
  confirmation_id: string;
  expires_at: string;
  restaurant_id: string;
  restaurant_name: string;
  delivery_address: string;
  delivery_city: string;
  distance_km: number;
  eta_minutes: number;
  items: { dish_id: string; name: string; unit_price: number; quantity: number; line_total: number; veg_type: string; jain_friendly: boolean }[];
  subtotal: number;
  delivery_fee: number;
  packaging_fee: number;
  tax_amount: number;
  total_amount: number;
  requires_high_value_confirmation: boolean;
  exceeds_user_budget: boolean;
  warnings: string[];
  message: string;
}

export interface OrderStatusEvent {
  status: string;
  note: string;
  changed_at: string;
}

export interface Order {
  order_id: string;
  restaurant_id: string;
  restaurant_name: string;
  status: 'PLACED' | 'ACCEPTED' | 'PREPARING' | 'OUT_FOR_DELIVERY' | 'DELIVERED' | 'CANCELLED';
  can_cancel: boolean;
  delivery_address: string;
  delivery_city: string;
  distance_km: number;
  eta_minutes: number;
  remaining_eta_minutes: number;
  subtotal: number;
  delivery_fee: number;
  packaging_fee: number;
  tax_amount: number;
  total_amount: number;
  cancel_reason?: string | null;
  placed_at: string;
  items: { dish_id: string; name: string; unit_price: number; quantity: number; line_total: number; veg_type: string; jain_friendly: boolean }[];
  status_history: OrderStatusEvent[];
}

export interface ToolTrace {
  id: string;
  tool: string;
  args: Record<string, unknown>;
  status: 'running' | 'ok' | 'blocked';
  summary?: string;
  latency_ms?: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  tool_traces: ToolTrace[];
  preview?: OrderPreview;
  order?: Order;
  created_at?: string;
}

export interface PreferencesSummary {
  has_history: boolean;
  usual_order_summary: string | null;
  top_restaurants: { restaurant_id: string; name: string; count: number }[];
  top_cuisines: { cuisine: string; count: number }[];
  top_dishes: { dish_id: string; name: string; restaurant_id: string; count: number }[];
}

export interface GroupOrder {
  id: string;
  share_code: string;
  title: string;
  status: string;
  restaurant_id: string;
  restaurant_name: string;
  restaurant_city: string;
  host_user_id: string;
  total_items: number;
  subtotal: number;
  participants: {
    name: string;
    participant_total: number;
    items: {
      id: string;
      dish_id: string;
      dish_name: string;
      veg_type: string;
      unit_price: number;
      quantity: number;
      line_total: number;
      participant_name: string;
    }[];
  }[];
}
