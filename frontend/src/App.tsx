import { useEffect, useState } from 'react'
import { api, setToken, getToken } from './api'
import type { UserInfo } from './api'
import AuthScreen from './screens/AuthScreen'
import CampaignsScreen from './screens/CampaignsScreen'
import ChatScreen from './screens/ChatScreen'
import CharacterScreen from './screens/CharacterScreen'

type View =
  | { kind: 'auth' }
  | { kind: 'campaigns' }
  | { kind: 'chat'; campaignId: string }
  | { kind: 'character'; campaignId: string; editing: boolean }

/** QuestStudio — корневой компонент: авторизация -> кампании -> чат. */
function App() {
  const [view, setView] = useState<View>({ kind: 'auth' })
  const [user, setUser] = useState<UserInfo | null>(null)
  const [checking, setChecking] = useState(true)

  // Если в localStorage есть токен — сразу проверяем его и входим
  useEffect(() => {
    let active = true
    ;(async () => {
      if (getToken()) {
        try {
          const me = await api.me()
          if (active) {
            setUser(me)
            setView({ kind: 'campaigns' })
          }
        } catch {
          setToken(null)
        }
      }
      if (active) setChecking(false)
    })()
    return () => {
      active = false
    }
  }, [])

  function handleLogout() {
    setToken(null)
    setUser(null)
    setView({ kind: 'auth' })
  }

  if (checking) {
    return (
      <div className="min-h-screen flex items-center justify-center text-gray-500">
        Загрузка QuestStudio…
      </div>
    )
  }

  if (view.kind === 'auth' || !user) {
    return (
      <AuthScreen
        onAuthed={(u) => {
          setUser(u)
          setView({ kind: 'campaigns' })
        }}
      />
    )
  }

  if (view.kind === 'character') {
    return (
      <CharacterScreen
        campaignId={view.campaignId}
        editing={view.editing}
        onDone={() => setView({ kind: 'chat', campaignId: view.campaignId })}
        onCancel={() => setView({ kind: 'chat', campaignId: view.campaignId })}
      />
    )
  }

  if (view.kind === 'chat') {
    return (
      <ChatScreen
        campaignId={view.campaignId}
        onBack={() => setView({ kind: 'campaigns' })}
        onManageCharacter={(editing) =>
          setView({ kind: 'character', campaignId: view.campaignId, editing })
        }
      />
    )
  }

  return (
    <CampaignsScreen
      user={user}
      onLogout={handleLogout}
      onOpenCampaign={(campaignId) => setView({ kind: 'chat', campaignId })}
    />
  )
}

export default App