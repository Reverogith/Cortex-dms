import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login as apiLogin, register as apiRegister } from '../api'
import { useAuth } from '../AuthContext'

export default function LoginPage() {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [password2, setPassword2] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const { login } = useAuth()
  const navigate = useNavigate()

  const switchMode = (m: 'login' | 'register') => {
    setMode(m)
    setError('')
    setPassword('')
    setPassword2('')
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')

    if (mode === 'register') {
      if (password.length < 8) { setError('Passwort muss mindestens 8 Zeichen haben.'); return }
      if (password !== password2) { setError('Passwörter stimmen nicht überein.'); return }
    }

    setLoading(true)
    try {
      if (mode === 'register') {
        await apiRegister(username, password)
        // Nach Registrierung direkt einloggen
        const { access_token } = await apiLogin(username, password)
        await login(access_token)
      } else {
        const { access_token } = await apiLogin(username, password)
        await login(access_token)
      }
      navigate('/')
    } catch (e: any) {
      setError(e.message || (mode === 'login' ? 'Anmeldung fehlgeschlagen' : 'Registrierung fehlgeschlagen'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-gray-50 flex items-center justify-center">
      <div className="bg-white rounded-2xl shadow-sm border border-gray-200 p-8 w-full max-w-sm">
        <h1 className="text-2xl font-bold text-gray-900 mb-1">Cortex DMS</h1>
        <p className="text-sm text-gray-500 mb-6">Lokales KI-Dokumentenmanagement</p>

        {/* Tab-Toggle */}
        <div className="flex rounded-lg bg-gray-100 p-1 mb-6">
          <button
            type="button"
            onClick={() => switchMode('login')}
            className={`flex-1 py-1.5 text-sm font-medium rounded-md transition-colors ${
              mode === 'login' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            Anmelden
          </button>
          <button
            type="button"
            onClick={() => switchMode('register')}
            className={`flex-1 py-1.5 text-sm font-medium rounded-md transition-colors ${
              mode === 'register' ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            Registrieren
          </button>
        </div>

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Nutzername</label>
            <input
              type="text" value={username} onChange={e => setUsername(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="alice" required autoFocus minLength={3}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Passwort</label>
            <input
              type="password" value={password} onChange={e => setPassword(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              placeholder="••••••••" required minLength={8}
            />
            {mode === 'register' && (
              <p className="text-xs text-gray-400 mt-1">Mindestens 8 Zeichen</p>
            )}
          </div>
          {mode === 'register' && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Passwort wiederholen</label>
              <input
                type="password" value={password2} onChange={e => setPassword2(e.target.value)}
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                placeholder="••••••••" required
              />
            </div>
          )}

          {error && <p className="text-sm text-red-600">{error}</p>}

          <button
            type="submit" disabled={loading}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-medium rounded-lg py-2 text-sm transition-colors"
          >
            {loading
              ? (mode === 'login' ? 'Anmelden…' : 'Registrieren…')
              : (mode === 'login' ? 'Anmelden' : 'Konto erstellen')
            }
          </button>
        </form>
      </div>
    </div>
  )
}
