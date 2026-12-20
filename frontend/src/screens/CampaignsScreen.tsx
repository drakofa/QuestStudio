import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { CampaignItem, UserInfo } from '../api'
import AiConsolePanel from './AiConsolePanel'

interface Props {
  user: UserInfo
  onLogout: () => void
  onOpenCampaign: (campaignId: string) => void
}

/** Lobby: список кампаний пользователя + создание новой через Архитектора. */
export default function CampaignsScreen({ user, onLogout, onOpenCampaign }: Props) {
  const [items, setItems] = useState<CampaignItem[]>([])
  const [prompt, setPrompt] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      const data = await api.listCampaigns()
      setItems(data.items)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ошибка загрузки')
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function create(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setNotice(null)
    setBusy(true)
    try {
      const result = await api.createCampaign(prompt || 'Эпичное фэнтези-приключение')
      setNotice(
        `Мир «${result.world_name}» создан: локаций ${result.locations_created}, квестов ${result.quests_created} ✨`,
      )
      setPrompt('')
      // Требование задания: при создании кампании игрок сразу переходит
      // к созданию персонажа (открываем чат — там появится экран героя)
      if (typeof result.campaign_id === 'string') {
        onOpenCampaign(result.campaign_id)
      } else {
        await load()
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось создать кампанию')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen p-6 max-w-3xl mx-auto space-y-6">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-amber-400">🎲 QuestStudio</h1>
        <div className="flex items-center gap-3 text-sm text-gray-400">
          <span>{user.username}</span>
          <button
            onClick={onLogout}
            className="rounded-lg border border-gray-700 px-3 py-1 hover:border-red-500 hover:text-red-400 transition-colors cursor-pointer"
          >
            Выйти
          </button>
        </div>
      </header>

      <form
        onSubmit={create}
        className="space-y-3 rounded-2xl border border-gray-800 bg-gray-900/60 p-6"
      >
        <h2 className="font-semibold text-lg">Новая кампания (ИИ-Архитектор)</h2>
        <input
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Опишите сеттинг: например, «нуар-детектив в портовом городе эльфов»"
          className="w-full rounded-lg bg-gray-950 border border-gray-700 px-4 py-3 focus:outline-none focus:border-amber-500"
        />
        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-lg bg-amber-600 hover:bg-amber-500 disabled:opacity-50 px-4 py-3 font-semibold transition-colors cursor-pointer"
        >
          {busy ? 'Архитектор строит мир…' : 'Создать кампанию'}
        </button>
        {notice && <p className="text-sm text-emerald-400">{notice}</p>}
        {error && <p className="text-sm text-red-400">{error}</p>}
      </form>

      {/* ИИ-консоль: взаимодействие с Оркестратором и диагностика туннеля */}
      <AiConsolePanel />

      <section className="space-y-3">
        <h2 className="font-semibold text-lg text-gray-300">Мои кампании</h2>
        {items.length === 0 && (
          <p className="text-gray-500 text-sm">Пока пусто — создайте первую кампанию выше.</p>
        )}
        {items.map((c) => (
          <div
            key={c.id}
            className="flex items-center justify-between rounded-xl border border-gray-800 bg-gray-900/40 p-4"
          >
            <div>
              <p className="font-medium">{c.name}</p>
              <p className="text-xs text-gray-500">
                статус: {c.status} · создана {new Date(c.created_at).toLocaleString('ru-RU')}
              </p>
            </div>
            <button
              onClick={() => onOpenCampaign(c.id)}
              className="rounded-lg bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-sm font-semibold transition-colors cursor-pointer"
            >
              Играть →
            </button>
          </div>
        ))}
      </section>
    </div>
  )
}