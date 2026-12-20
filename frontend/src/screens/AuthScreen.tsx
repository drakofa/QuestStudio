import { useState } from 'react'
import type { FormEvent } from 'react'
import { api, setToken } from '../api'
import type { UserInfo } from '../api'

/** Экран входа / регистрации (Задание 4). */
export default function AuthScreen({ onAuthed }: { onAuthed: (user: UserInfo) => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      const result =
        mode === 'login'
          ? await api.login(username, password)
          : await api.register(username, email, password)
      setToken(result.token)
      onAuthed(result.user)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось выполнить запрос')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <form
        onSubmit={submit}
        className="w-full max-w-md space-y-4 rounded-2xl border border-gray-800 bg-gray-900/60 p-8 shadow-xl"
      >
        <h1 className="text-3xl font-bold bg-gradient-to-r from-amber-400 to-red-500 bg-clip-text text-transparent text-center">
          🎲 QuestStudio
        </h1>
        <p className="text-center text-gray-400 text-sm">
          D&amp;D квесты с ИИ — {mode === 'login' ? 'вход в партию' : 'создание аккаунта'}
        </p>

        <input
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          placeholder="Имя героя (логин)"
          required
          minLength={3}
          className="w-full rounded-lg bg-gray-950 border border-gray-700 px-4 py-3 focus:outline-none focus:border-amber-500"
        />
        {mode === 'register' && (
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email"
            required
            className="w-full rounded-lg bg-gray-950 border border-gray-700 px-4 py-3 focus:outline-none focus:border-amber-500"
          />
        )}
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Пароль (минимум 8 символов)"
          required
          minLength={8}
          className="w-full rounded-lg bg-gray-950 border border-gray-700 px-4 py-3 focus:outline-none focus:border-amber-500"
        />

        {error && (
          <p className="rounded-lg bg-red-950/60 border border-red-800 px-4 py-2 text-sm text-red-300">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-lg bg-amber-600 hover:bg-amber-500 disabled:opacity-50 px-4 py-3 font-semibold transition-colors cursor-pointer"
        >
          {busy ? 'Мгновение…' : mode === 'login' ? 'Войти' : 'Создать аккаунт'}
        </button>

        <button
          type="button"
          onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(null) }}
          className="w-full text-sm text-gray-400 hover:text-amber-400 transition-colors cursor-pointer"
        >
          {mode === 'login' ? 'Нет аккаунта? Зарегистрироваться' : 'Уже есть аккаунт? Войти'}
        </button>
      </form>
    </div>
  )
}