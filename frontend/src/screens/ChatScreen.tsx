import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { CampaignDetails, ChatMessage } from '../api'

interface Props {
  campaignId: string
  onBack: () => void
}

/** Игровой чат кампании: игрок ведёт партию с ботом-Мастером и НПС. */
export default function ChatScreen({ campaignId, onBack }: Props) {
  const [details, setDetails] = useState<CampaignDetails | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [chatId, setChatId] = useState<string | null>(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [routeInfo, setRouteInfo] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  // Открыть чат и загрузить всё при входе на экран
  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const [d, chat] = await Promise.all([
          api.campaignDetails(campaignId),
          api.openChat(campaignId),
        ])
        if (!active) return
        setDetails(d)
        setChatId(chat.chat_id)
        const history = await api.chatHistory(chat.chat_id)
        if (active) setMessages(history.items)
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Ошибка загрузки чата')
      }
    })()
    return () => {
      active = false
    }
  }, [campaignId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = useCallback(
    async (e: FormEvent) => {
      e.preventDefault()
      if (!chatId || !input.trim()) return
      const text = input.trim()
      setInput('')
      setBusy(true)
      setError(null)
      try {
        const turn = await api.sendMessage(chatId, text)
        if (turn.blocked) {
          setError(turn.reply ?? 'Сообщение отклонено оркестратором')
        } else {
          const sender = turn.sender ?? turn.npc_name ?? 'Бот'
          setRouteInfo(`Ответил: ${sender} · маршрут: ${turn.route} · движок: ${turn.engine}`)
          setMessages((prev) => [
            ...prev,
            { id: `local-${Date.now()}`, sender: 'Вы', text, created_at: new Date().toISOString() },
            { id: `bot-${Date.now()}`, sender, text: turn.reply ?? '', created_at: new Date().toISOString() },
          ])
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Не удалось отправить сообщение')
      } finally {
        setBusy(false)
      }
    },
    [chatId, input],
  )
  async function quickRoll() {
    if (!chatId) return
    setBusy(true)
    try {
      const roll = await api.rollDice()
      setMessages((prev) => [
        ...prev,
        { id: `roll-${Date.now()}`, sender: '🎲 Бросок', text: roll.description, created_at: new Date().toISOString() },
      ])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Бросок не удался')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen flex flex-col max-w-3xl mx-auto p-4 gap-4">
      <header className="flex items-center gap-3">
        <button
          onClick={onBack}
          className="rounded-lg border border-gray-700 px-3 py-1 text-sm hover:border-amber-500 transition-colors cursor-pointer"
        >
          ← Кампании
        </button>
        <div>
          <h1 className="font-bold text-amber-400">{details?.name ?? 'Кампания'}</h1>
          {details?.world && (
            <p className="text-xs text-gray-500">мир: {details.world.name}</p>
          )}
        </div>
      </header>

      {details && details.locations.length > 0 && (
        <p className="text-xs text-gray-500 truncate">
          📍 {details.locations.map((l) => l.name).join(' · ')} — квестов: {details.quests.length}
        </p>
      )}

      <div className="flex-1 space-y-3 overflow-y-auto rounded-2xl border border-gray-800 bg-gray-900/40 p-4 min-h-[50vh]">
        {messages.length === 0 && (
          <p className="text-gray-500 text-sm text-center mt-8">
            Чат открыт. Напишите реплику персонажа — Оркестратор решит, кто ответит: НПС или Мастер игры.
          </p>
        )}
        {messages.map((m) => {
          const isPlayer = m.sender === 'Вы'
          return (
            <div key={m.id} className={`flex ${isPlayer ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[80%] rounded-2xl px-4 py-2 text-sm whitespace-pre-wrap ${
                  isPlayer
                    ? 'bg-indigo-600/80 text-white'
                    : 'bg-gray-800 text-gray-100 border border-gray-700'
                }`}
              >
                {!isPlayer && (
                  <p className="text-[11px] font-semibold text-amber-400 mb-1">{m.sender}</p>
                )}
                {m.text}
              </div>
            </div>
          )
        })}
        <div ref={bottomRef} />
      </div>

      {routeInfo && <p className="text-[11px] text-gray-500">{routeInfo}</p>}
      {error && (
        <p className="rounded-lg bg-red-950/60 border border-red-800 px-3 py-2 text-sm text-red-300">
          {error}
        </p>
      )}

      <form onSubmit={send} className="flex gap-2">
        <button
          type="button"
          onClick={quickRoll}
          disabled={busy || !chatId}
          title="Бросить k20 (скрипт, без ИИ)"
          className="rounded-lg bg-gray-800 hover:bg-gray-700 disabled:opacity-50 px-4 text-xl transition-colors cursor-pointer"
        >
          🎲
        </button>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Реплика персонажа или действие…"
          disabled={busy || !chatId}
          className="flex-1 rounded-lg bg-gray-950 border border-gray-700 px-4 py-3 focus:outline-none focus:border-amber-500 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={busy || !chatId || !input.trim()}
          className="rounded-lg bg-amber-600 hover:bg-amber-500 disabled:opacity-50 px-6 font-semibold transition-colors cursor-pointer"
        >
          {busy ? '…' : '▶'}
        </button>
      </form>
    </div>
  )
}