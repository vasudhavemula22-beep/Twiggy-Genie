import type {
  Address,
  Cart,
  GroupOrder,
  Order,
  OrderPreview,
  PreferencesSummary,
  Restaurant,
  Dish,
  User,
} from '../types';

const TOKEN_KEY = 'twiggy_genie_token';
const API_BASE = (((import.meta as any).env?.VITE_API_BASE_URL as string | undefined) || '')
  .trim()
  .replace(/\/+$/, '');

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  const res = await fetch(apiUrl(path), { ...options, headers });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    let code: string | undefined;
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') {
        msg = body.detail;
      } else if (body.detail && typeof body.detail === 'object') {
        msg = body.detail.message || JSON.stringify(body.detail);
        code = body.detail.code;
      } else if (body.error) {
        msg = body.error;
      }
    } catch {
      // ignore non-json
    }
    throw new ApiError(msg, res.status, code);
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Auth & Profile
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    diet: string;
    allergens: string[];
    default_budget: number;
    city: string;
    address_line1?: string;
    pincode?: string;
  }) => request<{ access_token: string; user: User }>('/api/auth/register', { method: 'POST', body: JSON.stringify(payload) }),

  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  logout: () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }),
  me: () => request<User>('/api/auth/me'),
  updateProfile: (payload: Partial<{ full_name: string; diet: string; allergens: string[]; default_budget: number; city: string; phone: string }>) =>
    request<User>('/api/profile', { method: 'PUT', body: JSON.stringify(payload) }),
  addAddress: (payload: { label: string; line1: string; city: string; pincode: string; is_default: boolean }) =>
    request<Address>('/api/addresses', { method: 'POST', body: JSON.stringify(payload) }),
  preferences: () => request<PreferencesSummary>('/api/preferences'),

  // Meta & Discovery
  metaCities: () => request<{ cities: string[]; cuisines: string[] }>('/api/meta/cities'),
  restaurants: (params: Record<string, string | number | boolean | undefined>) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) sp.set(k, String(v));
    });
    return request<{ count: number; restaurants: Restaurant[] }>(`/api/restaurants?${sp.toString()}`);
  },
  menu: (restaurantId: string, params: Record<string, string | number | boolean | undefined> = {}) => {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) sp.set(k, String(v));
    });
    const qs = sp.toString();
    return request<{ restaurant: Restaurant; dishes: Dish[]; total_dishes: number }>(
      `/api/restaurants/${restaurantId}/menu${qs ? `?${qs}` : ''}`
    );
  },

  // Cart
  getCart: () => request<Cart>('/api/cart'),
  addToCart: (dish_id: string, quantity = 1, replace_cart = false) =>
    request<Cart>('/api/cart/items', { method: 'POST', body: JSON.stringify({ dish_id, quantity, replace_cart }) }),
  updateCartItem: (dish_id: string, quantity: number) =>
    request<Cart>(`/api/cart/items/${dish_id}`, { method: 'PUT', body: JSON.stringify({ quantity }) }),
  removeCartItem: (dish_id: string) => request<Cart>(`/api/cart/items/${dish_id}`, { method: 'DELETE' }),
  clearCart: () => request<Cart>('/api/cart', { method: 'DELETE' }),

  // Orders
  previewOrder: (address_id?: string) =>
    request<OrderPreview>('/api/orders/preview', { method: 'POST', body: JSON.stringify({ address_id: address_id || null }) }),
  placeOrder: (confirmation_id: string, confirm_high_value = false) =>
    request<Order>('/api/orders/place', { method: 'POST', body: JSON.stringify({ confirmation_id, confirm_high_value }) }),
  orders: () => request<{ count: number; orders: Order[] }>('/api/orders'),
  order: (orderId: string) => request<Order>(`/api/orders/${orderId}`),
  cancelOrder: (orderId: string, reason = 'Cancelled by user') =>
    request<Order>(`/api/orders/${orderId}/cancel`, { method: 'POST', body: JSON.stringify({ reason }) }),
  simulateNext: (orderId: string) => request<Order>(`/api/orders/${orderId}/simulate-next`, { method: 'POST' }),

  // Agent
  agentStatus: () => request<{ gemini_configured: boolean; model: string; mcp_endpoint: string }>('/api/agent/status'),
  agentSessions: () => request<{ sessions: { id: string; title: string; updated_at: string }[] }>('/api/agent/sessions'),
  agentMessages: (sessionId: string) =>
    request<{ session_id: string; title: string; messages: { id: string; role: 'user' | 'assistant' | 'system'; content: string; tool_traces: any[]; created_at: string }[] }>(
      `/api/agent/sessions/${sessionId}/messages`
    ),

  // Group Orders (Bonus)
  createGroup: (restaurant_id: string, title: string) =>
    request<GroupOrder>('/api/groups', { method: 'POST', body: JSON.stringify({ restaurant_id, title }) }),
  getGroup: (code: string) => request<GroupOrder>(`/api/groups/${code}`),
  addGroupItem: (code: string, participant_name: string, dish_id: string, quantity = 1) =>
    request<GroupOrder>(`/api/groups/${code}/items`, { method: 'POST', body: JSON.stringify({ participant_name, dish_id, quantity }) }),
  checkoutGroup: (code: string) => request<Cart>(`/api/groups/${code}/checkout`, { method: 'POST' }),
};

export interface StreamEvent {
  event: string;
  data: any;
}

export async function streamGenieChat(
  message: string,
  sessionId: string | null,
  language: string,
  onEvent: (evt: StreamEvent) => void
): Promise<void> {
  const token = getStoredToken();
  const res = await fetch(apiUrl('/api/agent/chat/stream'), {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ message, session_id: sessionId, language }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Chat stream failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const chunks = buffer.split('\n\n');
    buffer = chunks.pop() || '';
    for (const chunk of chunks) {
      const lines = chunk.split('\n');
      let event = 'message';
      let dataStr = '';
      for (const line of lines) {
        if (line.startsWith('event:')) event = line.slice(6).trim();
        else if (line.startsWith('data:')) dataStr += line.slice(5).trim();
      }
      if (dataStr) {
        try {
          onEvent({ event, data: JSON.parse(dataStr) });
        } catch {
          onEvent({ event, data: { text: dataStr } });
        }
      }
    }
  }
}
