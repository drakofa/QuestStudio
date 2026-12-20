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
  npcs: { tag: string; name: string; description: string | null; hostility: string }[]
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

// ---------- Задание 5: персонажи ----------

export interface SpellInfo {
  name: string
  level: number
  school: string | null
  description: string | null
  allowed_classes: string[]
}

export interface CharacterOptions {
  classes: { name: string; description: string | null; default_stats: Record<string, number> }[]
  races: { name: string; description: string | null }[]
  spells: SpellInfo[]
}

export interface CharacterSheet {
  id: string
  name: string | null
  level: number
  hp: number
  experience: number
  class: string | null
  race: string | null
  campaign_id: string | null
  stats: Record<string, number>
  modifiers: Record<string, number>
  spells: { name: string; level: number; school: string | null; description: string | null }[]
  inventory: { holder_id: string; name: string; description: string | null; weight: number }[]
}

// ---------- Задание 6: ИИ-диагностика и Оркестратор ----------

export interface AiStatus {
  llm_available: boolean
  mode: string
  base_url: string
  roles: Record<string, { model: string; temperature: number }>
}

export interface OrchestratorDecision {
  safe: boolean
  route: 'npc' | 'architect'
  reason: string
  context_for_ai: string
  engine: 'llm' | 'heuristic'
  llm_error?: string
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

  // ---------- Персонажи (Задание 5) ----------
  charOptions: () => request<CharacterOptions>('/game/character-options', undefined, 'GET'),
  createCharacter: (payload: {
    name: string
    class_name: string
    race_name?: string | null
    stats?: Record<string, number>
    spell_names?: string[]
    campaign_id?: string | null
  }) => request<{ id: string; name: string; hp: number }>('/characters', payload),
  myCharacter: (campaignId: string) =>
    request<{ character: CharacterSheet | null }>(
      `/campaigns/${campaignId}/my-character`,
      undefined,
      'GET',
    ),
  sheet: (charId: string) =>
    request<CharacterSheet>(`/characters/${charId}/sheet`, undefined, 'GET'),
  editCharacter: (
    charId: string,
    patch: Partial<{
      name: string
      hp: number
      class_name: string
      stats: Record<string, number>
      spell_names: string[]
    }>,
  ) => request<CharacterSheet>(`/characters/${charId}`, patch, 'PATCH'),
  addItem: (charId: string, itemName: string) =>
    request<{ holder_id: string; item: string }>(
      `/characters/${charId}/inventory`,
      { item_name: itemName },
    ),
  removeItem: (charId: string, holderId: string) =>
    request<{ ok: boolean }>(
      `/characters/${charId}/inventory/${holderId}`,
      undefined,
      'DELETE',
    ),

  // ---------- ИИ-консоль (Задание 6) ----------
  aiStatus: () => request<AiStatus>('/ai/status', undefined, 'GET'),
  aiPing: (message = 'Напиши одно слово: готов') =>
    request<{ ok: boolean; reply?: string; error?: string }>('/ai/ping', { message }),
  aiModels: () =>
    request<{ available: boolean; models: string[]; total?: number; hint?: string; error?: string }>(
      '/ai/models',
      undefined,
      'GET',
    ),
  orchestratorInspect: (message: string) =>
    request<OrchestratorDecision>('/orchestrator/inspect', { message }),
}