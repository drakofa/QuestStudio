import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { CharacterOptions, CharacterSheet } from '../api'

const STAT_LABELS: Record<string, string> = {
  strength: 'Сила',
  dexterity: 'Ловкость',
  constitution: 'Телосложение',
  intelligence: 'Интеллект',
  wisdom: 'Мудрость',
  charisma: 'Харизма',
}

interface Props {
  campaignId: string | null
  /** Режим редактирования существующего персонажа кампании */
  editing?: boolean
  onDone: () => void
  onCancel?: () => void
}

/** Меню создания / редактирования персонажа (Задание 5). */
export default function CharacterScreen({ campaignId, editing = false, onDone, onCancel }: Props) {
  const [options, setOptions] = useState<CharacterOptions | null>(null)
  const [existingChar, setExistingChar] = useState<CharacterSheet | null>(null)
  const [name, setName] = useState('')
  const [className, setClassName] = useState('')
  const [raceName, setRaceName] = useState('')
  const [stats, setStats] = useState<Record<string, number>>({})
  const [spells, setSpells] = useState<Set<string>>(new Set())
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  // В режиме правки подтягиваем текущий лист персонажа кампании
  useEffect(() => {
    let active = true
    if (editing && campaignId) {
      api
        .myCharacter(campaignId)
        .then((mine) => {
          if (!active || !mine.character) return
          const c = mine.character
          setExistingChar(c)
          setName(c.name ?? '')
          setClassName(c.class ?? '')
          setRaceName(c.race ?? '')
          setStats(c.stats ?? {})
          setSpells(new Set(c.spells.map((s) => s.name)))
        })
        .catch((err) => setError(err instanceof Error ? err.message : 'Персонаж не найден'))
    }
    return () => {
      active = false
    }
  }, [editing, campaignId])

  useEffect(() => {
    let active = true
    api
      .charOptions()
      .then((opts) => {
        if (!active) return
        setOptions(opts)
        // При выборе класса подставляем рекомендованные характеристики
        const preset = opts.classes.find((c) => c.name === className)?.default_stats
        if (!editing && preset && Object.keys(stats).length === 0) {
          setStats({ ...preset })
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Ошибка загрузки меню'))
    return () => {
      active = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const availableSpells = useMemo(() => {
    if (!options || !className) return []
    return options.spells.filter(
      (s) => s.allowed_classes.length === 0 || s.allowed_classes.includes(className),
    )
  }, [options, className])

  function pickClass(name: string) {
    setClassName(name)
    setSpells(new Set())
    const preset = options?.classes.find((c) => c.name === name)?.default_stats
    if (preset) setStats({ ...preset })
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!className) {
      setError('Выберите класс персонажа')
      return
    }
    setBusy(true)
    setError(null)
    try {
      if (existingChar) {
        await api.editCharacter(existingChar.id, {
          name,
          hp: existingChar.hp,
          stats,
          spell_names: [...spells],
          class_name: className,
        })
      } else {
        await api.createCharacter({
          name,
          class_name: className,
          race_name: raceName || null,
          stats,
          spell_names: [...spells],
          campaign_id: campaignId,
        })
      }
      onDone()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось сохранить персонажа')
    } finally {
      setBusy(false)
    }
  }

  if (!options) {
    return (
      <div className="min-h-screen flex items-center justify-center text-gray-400">
        Загрузка кузницы героев…
      </div>
    )
  }

  return (
    <div className="min-h-screen p-6 max-w-3xl mx-auto">
      <header className="flex items-center gap-3 mb-6">
        {onCancel && (
          <button
            onClick={onCancel}
            className="rounded-lg border border-gray-700 px-3 py-1 text-sm hover:border-amber-500 transition-colors cursor-pointer"
          >
            ← Назад
          </button>
        )}
        <h1 className="text-2xl font-bold text-amber-400">
          {editing ? '✏️ Редактирование персонажа' : '⚔️ Создание персонажа'}
        </h1>
      </header>

      <form onSubmit={submit} className="space-y-6">
        {/* Имя */}
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Имя героя"
          required
          minLength={2}
          className="w-full rounded-lg bg-gray-950 border border-gray-700 px-4 py-3 focus:outline-none focus:border-amber-500"
        />

        {/* Класс */}
        <section>
          <h2 className="font-semibold mb-2 text-gray-300">Класс</h2>
          <div className="grid grid-cols-2 gap-3">
            {options.classes.map((c) => (
              <button
                key={c.name}
                type="button"
                onClick={() => pickClass(c.name)}
                className={`rounded-xl border p-3 text-left transition-colors cursor-pointer ${
                  className === c.name
                    ? 'border-amber-500 bg-amber-500/10'
                    : 'border-gray-800 bg-gray-900/40 hover:border-gray-600'
                }`}
              >
                <p className="font-semibold">{c.name}</p>
                <p className="text-xs text-gray-500">{c.description}</p>
              </button>
            ))}
          </div>
        </section>

        {/* Раса */}
        <section>
          <h2 className="font-semibold mb-2 text-gray-300">Раса</h2>
          <select
            value={raceName}
            onChange={(e) => setRaceName(e.target.value)}
            className="w-full rounded-lg bg-gray-950 border border-gray-700 px-4 py-3 focus:outline-none focus:border-amber-500"
          >
            <option value="">— без расы —</option>
            {options.races.map((r) => (
              <option key={r.name} value={r.name}>
                {r.name}
              </option>
            ))}
          </select>
        </section>
        {/* Характеристики */}
        <section>
          <h2 className="font-semibold mb-2 text-gray-300">Характеристики</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {Object.entries(STAT_LABELS).map(([key, label]) => (
              <label key={key} className="rounded-xl border border-gray-800 bg-gray-900/40 p-3">
                <span className="block text-xs text-gray-400">{label}</span>
                <div className="flex items-center justify-between mt-1">
                  <button
                    type="button"
                    onClick={() =>
                      setStats((prev) => ({ ...prev, [key]: Math.max(1, (prev[key] ?? 10) - 1) }))
                    }
                    className="w-8 h-8 rounded-lg bg-gray-800 hover:bg-gray-700 transition-colors cursor-pointer"
                  >
                    −
                  </button>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={stats[key] ?? 10}
                    onChange={(e) =>
                      setStats((prev) => ({
                        ...prev,
                        [key]: Math.min(20, Math.max(1, Number(e.target.value) || 10)),
                      }))
                    }
                    className="w-14 text-center bg-transparent text-lg font-bold focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() =>
                      setStats((prev) => ({ ...prev, [key]: Math.min(20, (prev[key] ?? 10) + 1) }))
                    }
                    className="w-8 h-8 rounded-lg bg-gray-800 hover:bg-gray-700 transition-colors cursor-pointer"
                  >
                    +
                  </button>
                </div>
                <p className="text-[11px] text-gray-500 text-center mt-1">
                  мод:{' '}
                  {Math.floor(((stats[key] ?? 10) - 10) / 2) >= 0
                    ? `+${Math.floor(((stats[key] ?? 10) - 10) / 2)}`
                    : Math.floor(((stats[key] ?? 10) - 10) / 2)}
                </p>
              </label>
            ))}
          </div>
        </section>

        {/* Заклинания (для магических классов) */}
        {className && availableSpells.length > 0 && (
          <section>
            <h2 className="font-semibold mb-2 text-gray-300">
              Заклинания класса «{className}»
              <span className="ml-2 text-xs text-gray-500">
                выбрано: {spells.size} · максимум на 1 уровне: 3
              </span>
            </h2>
            <div className="grid sm:grid-cols-2 gap-2">
              {availableSpells.map((s) => {
                const checked = spells.has(s.name)
                return (
                  <label
                    key={s.name}
                    className={`rounded-xl border p-3 cursor-pointer transition-colors ${
                      checked
                        ? 'border-indigo-500 bg-indigo-500/10'
                        : 'border-gray-800 bg-gray-900/40 hover:border-gray-600'
                    }`}
                  >
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() =>
                          setSpells((prev) => {
                            const next = new Set(prev)
                            if (next.has(s.name)) next.delete(s.name)
                            else if (next.size < 3) next.add(s.name)
                            return next
                          })
                        }
                      />
                      <span className="font-medium text-sm">{s.name}</span>
                      <span className="ml-auto text-[11px] text-gray-500">
                        ур. {s.level} · {s.school}
                      </span>
                    </div>
                    <p className="text-xs text-gray-500 mt-1">{s.description}</p>
                  </label>
                )
              })}
            </div>
          </section>
        )}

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
          {busy
            ? 'Сохраняем…'
            : editing
              ? 'Сохранить изменения'
              : 'Отправиться в приключение!'}
        </button>
      </form>
    </div>
  )
}