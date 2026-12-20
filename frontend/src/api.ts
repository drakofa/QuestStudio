/**
 * API-клиент QuestStudio: обёртка fetch с JWT-токеном.
 * Все запросы идут через прокси Vite (/api -> backend:8000).
 */

const TOKEN_KEY = 'qs_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, body?: unknown, method = 'POST'): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json; charset=utf-8',
  }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  const res = await fetch(`/api${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  let data: unknown = {}
  try {
    data = await res.json()
  } catch {
    /* пустое тело */
  }
  if (!res.ok) {
    const detail = (data as { detail?: unknown }).detail
    const message =
      typeof detail === 'string' ? detail : `Ошибка запроса (${res.status})`
    throw new ApiError(message, res.status)
  }
  return data as T
}

// ---------- Типы ----------

export interface UserInfo {
  id: string
  username: string
  email: string
}

export interface CampaignItem {
  id: string
  name: string
  description: string | null
  status: string
  created_at: string
}

export interface CampaignDetails {
  id: string
  name: string
  description: string | null
  status: string
  world: { name: string; history: string | null } | null
  locations: { name: string; description: string | null }[]
  quests: { title: string; description: string | null; status: string }[]
}

export interface ChatMessage {
  id: string
  sender: string | null
  text: string | null
  created_at: string
}

export interface TurnResult {
  blocked: boolean
  route?: string | null
  reply?: string
  sender?: string
  npc_name?: string
  engine?: string
  reason?: string
}

// ---------- Эндпоинты ----------

export const api = {
  register: (username: string, email: string, password: string) =>
    request<{ token: string; user: UserInfo }>('/auth/register', {
      username,
      email,
      password,
    }),
  login: (username: string, password: string) =>
    request<{ token: string; user: UserInfo }>('/auth/login', { username, password }),
  me: () => request<UserInfo>('/auth/me', undefined, 'GET'),

  createCampaign: (prompt: string) =>
    request<Record<string, unknown>>('/campaigns', { prompt }),
  listCampaigns: () => request<{ items: CampaignItem[] }>('/campaigns', undefined, 'GET'),
  campaignDetails: (id: string) =>
    request<CampaignDetails>(`/campaigns/${id}`, undefined, 'GET'),

  openChat: (campaignId: string) =>
    request<{ chat_id: string }>('/chats', { campaign_id: campaignId }),
  chatHistory: (chatId: string) =>
    request<{ items: ChatMessage[] }>(`/chats/${chatId}/messages`, undefined, 'GET'),
  sendMessage: (chatId: string, text: string) =>
    request<TurnResult>(`/chats/${chatId}/messages`, { text }),

  rollDice: (payload?: Record<string, unknown>) =>
    request<{ description: string; engine: string }>('/dice/roll', payload ?? {}),
}