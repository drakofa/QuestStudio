import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { CampaignDetails, CharacterSheet, ChatMessage } from '../api'

interface Props {
  campaignId: string
  onBack: () => void
  /** Открыть экран создания/редактирования персонажа */
  onManageCharacter: (editing: boolean) => void
}

/** Игровой чат кампании: игрок ведёт партию с ботом-Мастером и НПС. */
export default function ChatScreen({ campaignId, onBack, onManageCharacter }: Props) {
  const [details, setDetails] = useState<CampaignDetails | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [chatId, setChatId] = useState<string | null>(null)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [routeInfo, setRouteInfo] = useState<string | null>(null)
  const [character, setCharacter] = useState<CharacterSheet | null>(null)
  const [panel, setPanel] = useState<'sheet' | 'inv' | 'spells' | null>(null)
  const [newItem, setNewItem] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  // Открыть чат и загрузить всё при входе на экран
  useEffect(() => {
    let active = true
    ;(async () => {
      try {
        const [d, chat, mine] = await Promise.all([
          api.campaignDetails(campaignId),
          api.openChat(campaignId),
          api.myCharacter(campaignId),
        ])
        if (!active) return
        setDetails(d)
        setChatId(chat.chat_id)
        setCharacter(mine.character)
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

  async function refreshCharacter() {
    try {
      const mine = await api.myCharacter(campaignId)
      setCharacter(mine.character)
    } catch {
      /* лист недоступен — не критично */
    }
  }

  async function grantNewItem(e: FormEvent) {
    e.preventDefault()
    if (!character || !newItem.trim()) return
    try {
      await api.addItem(character.id, newItem.trim())
      setNewItem('')
      await refreshCharacter()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось добавить предмет')
    }
  }

  async function dropItem(holderId: string) {
    if (!character) return
    try {
      await api.removeItem(character.id, holderId)
      await refreshCharacter()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось выбросить предмет')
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
          {details.npcs?.length ? ` · жителей: ${details.npcs.length}` : ''}
        </p>
      )}

      {/* ---- Персонаж: лист / инвентарь / заклинания (Задание 5) ---- */}
      {character ? (
        <div className="rounded-xl border border-gray-800 bg-gray-900/60 p-3 space-y-2">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-semibold text-amber-400">
              {character.name}
            </span>
            <span className="text-gray-500 text-xs">
              ур.{character.level} · {character.class}
              {character.race ? ` (${character.race})` : ''} · ❤️ {character.hp}
            </span>
            <div className="ml-auto flex gap-1">
              {(['sheet', 'inv', 'spells'] as const).map((p) => (
                <button
                  key={p}
                  onClick={() => setPanel(panel === p ? null : p)}
                  className={`rounded-lg px-3 py-1 text-xs transition-colors cursor-pointer ${
                    panel === p
                      ? 'bg-amber-600 text-white'
                      : 'bg-gray-800 hover:bg-gray-700'
                  }`}
                >
                  {p === 'sheet' ? '📜 Лист' : p === 'inv' ? '🎒 Инвентарь' : '✨ Заклинания'}
                </button>
              ))}
              <button
                onClick={() => onManageCharacter(true)}
                className="rounded-lg px-3 py-1 text-xs bg-gray-800 hover:bg-gray-700 transition-colors cursor-pointer"
              >
                ✏️ Изменить
              </button>
            </div>
          </div>

          {panel === 'sheet' && (
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 text-center text-xs">
              {Object.entries(character.stats).map(([key, value]) => (
                <div key={key} className="rounded-lg bg-gray-950 border border-gray-800 p-2">
                  <p className="text-gray-500 capitalize">{key.slice(0, 3).toUpperCase()}</p>
                  <p className="font-bold">{value}</p>
                  <p className="text-indigo-400">
                    {character.modifiers[key] >= 0 ? '+' : ''}
                    {character.modifiers[key]}
                  </p>
                </div>
              ))}
            </div>
          )}

          {panel === 'inv' && (
            <div className="space-y-2 text-sm">
              {character.inventory.length === 0 && (
                <p className="text-gray-500 text-xs">Рюкзаки пусты…</p>
              )}
              {character.inventory.map((item) => (
                <div
                  key={item.holder_id}
                  className="flex items-center justify-between rounded-lg bg-gray-950 border border-gray-800 px-3 py-2"
                >
                  <div>
                    <p>{item.name} <span className="text-gray-600 text-xs">({item.weight} фн.)</span></p>
                    <p className="text-[11px] text-gray-500">{item.description}</p>
                  </div>
                  <button
                    onClick={() => dropItem(item.holder_id)}
                    title="Выбросить"
                    className="text-red-400 hover:text-red-300 cursor-pointer"
                  >
                    ✕
                  </button>
                </div>
              ))}
              <form onSubmit={grantNewItem} className="flex gap-2">
                <input
                  value={newItem}
                  onChange={(e) => setNewItem(e.target.value)}
                  placeholder="Найти/получить предмет…"
                  className="flex-1 rounded-lg bg-gray-950 border border-gray-700 px-3 py-1.5 text-xs focus:outline-none focus:border-amber-500"
                />
                <button
                  type="submit"
                  className="rounded-lg bg-gray-800 hover:bg-gray-700 px-3 text-xs transition-colors cursor-pointer"
                >
                  Взять
                </button>
              </form>
            </div>
          )}

          {panel === 'spells' && (
            <div className="space-y-1 text-sm">
              {character.spells.length === 0 && (
                <p className="text-gray-500 text-xs">
                  Нет известных заклинаний — измените персонажа и выберите их.
                </p>
              )}
              {character.spells.map((s) => (
                <div key={s.name} className="rounded-lg bg-gray-950 border border-gray-800 px-3 py-2">
                  <p>
                    ✨ {s.name}{' '}
                    <span className="text-gray-500 text-xs">
                      ур. {s.level} · {s.school}
                    </span>
                  </p>
                  <p className="text-[11px] text-gray-500">{s.description}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-xl border border-amber-700/50 bg-amber-950/30 p-4 text-center space-y-2">
          <p className="text-sm text-amber-200">
            Для игры нужен герой! Создайте персонажа — класс, раса, характеристики изаклинания.
          </p>
          <button
            onClick={() => onManageCharacter(false)}
            className="rounded-lg bg-amber-600 hover:bg-amber-500 px-4 py-2 text-sm font-semibold transition-colors cursor-pointer"
          >
            ⚔️ Создать персонажа
          </button>
        </div>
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