import { useState } from 'react'

/**
 * QuestStudio — стартовый экран frontend части.
 * ДНД-квесты с ИИ: здесь будет генерация квестов, NPC и локаций.
 */
function App() {
  const [prompt, setPrompt] = useState('')
  const [status, setStatus] = useState<string>('Инфраструктура готова ✅')

  async function checkBackend() {
    try {
      // Через прокси Vite: /api/* -> http://localhost:8000/*
      const res = await fetch('/api/ai/status')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setStatus(
        `Backend connected! Mode: ${data.mode} (${data.roles?.orchestrator?.model ?? '—'})`,
      )
    } catch {
      setStatus('Backend недоступен — запустите: docker compose up -d --build')
    }
  }

  return (
    <div className="min-h-screen flex flex-col items-center justify-center gap-6 p-8">
      <h1 className="text-5xl font-bold bg-gradient-to-r from-amber-400 to-red-500 bg-clip-text text-transparent">
        🎲 QuestStudio
      </h1>
      <p className="text-gray-400 text-lg">
        D&amp;D квесты с использованием ИИ — дипломный проект
      </p>

      <div className="w-full max-w-xl space-y-4 mt-4">
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Опишите сеттинг для генерации квеста..."
          className="w-full rounded-lg bg-gray-900 border border-gray-700 px-4 py-3
                     focus:outline-none focus:border-amber-500 transition-colors"
        />
        <button
          onClick={checkBackend}
          className="w-full rounded-lg bg-amber-600 hover:bg-amber-500 px-4 py-3
                     font-semibold transition-colors cursor-pointer"
        >
          Проверить соединение с backend
        </button>
        <p className="text-sm text-center text-gray-500">{status}</p>
      </div>
    </div>
  )
}

export default App