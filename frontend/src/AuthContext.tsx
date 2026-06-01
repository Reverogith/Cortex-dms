import { createContext, useContext, useState, useEffect } from 'react'
import type { ReactNode } from 'react'
import { getMe } from './api'
import type { User } from './types'

interface AuthCtx {
  user: User | null
  token: string
  login: (token: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthCtx>(null!)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [token, setToken] = useState(() => localStorage.getItem('token') || '')

  useEffect(() => {
    if (token) {
      getMe().then(setUser).catch(() => { setToken(''); localStorage.removeItem('token') })
    }
  }, [token])

  const login = async (t: string) => {
    localStorage.setItem('token', t)
    setToken(t)
    const u = await getMe()
    setUser(u)
  }

  const logout = () => {
    localStorage.removeItem('token')
    setToken('')
    setUser(null)
  }

  return <AuthContext.Provider value={{ user, token, login, logout }}>{children}</AuthContext.Provider>
}

export const useAuth = () => useContext(AuthContext)
