import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { AiStatus, OrchestratorDecision } from '../api'

/**
 * ИИ-консоль (Задание 6): интерфейс взаимодействия с ботом-Оркестратором.
 * Показывает режим работы (.env), модели трёх ролей, живой пинг провайдера
 * и анализ решения Оркестратора для произвольного сообщения.
 */
export default function AiConsolePanel() {
  const [status, setStatus] = useState<AiStatus | null>(null)
  const [open, setOpen] = useState(false)
  const [message, setMessage] = useState('')
  const [decision, setDecision] = useState<OrchestratorDecision | null>(null)
  const [pingResult, setPingResult] = useState<string | null>(null)
  const [modelsInfo, setModelsInfo] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const loadStatus = useCallback(async () => {
    try {
      setStatus(await api.aiStatus())
    } catch {
      setStatus(null)
    }
  }, [])

  useEffect(() => {
    void loadStatus()
  }, [loadStatus])

  async function analyze(e: FormEvent) {
    e.preventDefault()
    if (!message.trim()) return
    setBusy(true)
    setDecision(null)
    try {
      setDecision(await api.orchestratorInspect(message.trim()))
    } finally {
      setBusy(false)
    }
  }

  async function ping() {
    setBusy(true)
    setPingResult(null)
    try {
      const res = await api.aiPing()
      setPingResult(
        res.ok ? `✅ LLM ответил: ${res.reply}` : `❌ Ошибка: ${res.error ?? 'нет ответа'}`,
      )
    } catch (err) {
      setPingResult(`❌ ${err instanceof Error ? err.message : 'Ping не удался'}`)
    } finally {
      setBusy(false)
    }
  }

  async function showModels() {
    setModelsInfo(null)
    try {
      const res = await api.aiModels()
      setModelsInfo(
        res.available
          ? `Доступно моделей: ${res.total}. Примеры: ${res.models.slice(0, 8).join(', ')}`
          : `Модели недоступны: ${res.hint ?? res.error ?? 'проверьте .env'}`,
      )
    } catch (err) {
      setModelsInfo(err instanceof Error ? err.message : 'Ошибка запроса')
    }
  }
  return (
    <section className="rounded-2xl border border-gray-800 bg-gray-900/60">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-6 py-4 cursor-pointer"
      >
        <h2 className="font-semibold text-lg">🤖 ИИ-консоль Оркестратора</h2>
        <span className="text-xs text-gray-500">
          {status
            ? status.llm_available
              ? 'LLM подключён'
              : 'эвристический режим'
            : '…'}{' '}
          {open ? '▲' : '▼'}
        </span>
      </button>

      {open && (
        <div className="px-6 pb-6 space-y-4">
          {status && (
            <div className="grid sm:grid-cols-3 gap-2 text-xs">
              {Object.entries(status.roles).map(([role, cfg]) => (
                <div key={role} className="rounded-lg bg-gray-950 border border-gray-800 p-2">
                  <p className="font-semibold text-amber-400 capitalize">{role}</p>
                  <p className="text-gray-400">{cfg.model}</p>
                  <p className="text-gray-600">t° {cfg.temperature}</p>
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <button
              onClick={ping}
              disabled={busy}
              className="rounded-lg bg-gray-800 hover:bg-gray-700 disabled:opacity-50 px-3 py-1.5 text-xs transition-colors cursor-pointer"
            >
              📡 Ping LLM
            </button>
            <button
              onClick={showModels}
              disabled={busy}
              className="rounded-lg bg-gray-800 hover:bg-gray-700 disabled:opacity-50 px-3 py-1.5 text-xs transition-colors cursor-pointer"
            >
              📋 Модели туннеля
            </button>
            <button
              onClick={loadStatus}
              className="rounded-lg bg-gray-800 hover:bg-gray-700 px-3 py-1.5 text-xs transition-colors cursor-pointer"
            >
              🔄 Обновить статус
            </button>
          </div>
          {(pingResult || modelsInfo) && (
            <p className="text-xs text-gray-400 break-words">{pingResult ?? modelsInfo}</p>
          )}

          <form onSubmit={analyze} className="space-y-2">
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              rows={2}
              placeholder="Сообщение для анализа Оркестратором (безопасность + маршрутизация)…"
              className="w-full rounded-lg bg-gray-950 border border-gray-700 px-3 py-2 text-sm focus:outline-none focus:border-amber-500 resize-none"
            />
            <button
              type="submit"
              disabled={busy || !message.trim()}
              className="rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-xs font-semibold transition-colors cursor-pointer"
            >
              {busy ? 'Анализирую…' : '🔎 Проверить решение Оркестратора'}
            </button>
          </form>

          {decision && (
            <div className="rounded-xl border border-gray-700 bg-gray-950 p-3 text-xs space-y-1">
              <p>
                <span className="text-gray-500">Безопасно:</span>{' '}
                <span className={decision.safe ? 'text-emerald-400' : 'text-red-400'}>
                  {decision.safe ? 'да' : 'НЕТ — блокировка'}
                </span>
                {' · '}
                <span className="text-gray-500">Маршрут:</span>{' '}
                <span className="text-amber-400">
                  {decision.route === 'architect' ? 'Архитектор' : 'НПС'}
                </span>
                {' · '}
                <span className="text-gray-500">Движок:</span> {decision.engine}
              </p>
              <p className="text-gray-400">{decision.reason}</p>
              {decision.context_for_ai && (
                <p className="text-gray-500 italic">→ контекст далее: {decision.context_for_ai}</p>
              )}
              {decision.llm_error && (
                <p className="text-red-400/80 break-words">⚠ LLM-ошибка: {decision.llm_error}</p>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}