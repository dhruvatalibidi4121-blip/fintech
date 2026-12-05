import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react"
import { api, getToken, setToken } from "@/lib/api"
import type { User } from "@/lib/types"

interface AuthCtx {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (data: Record<string, unknown>) => Promise<Record<string, unknown>>
  logout: () => void
  refresh: () => Promise<void>
  setUser: (u: User) => void
}

const AuthContext = createContext<AuthCtx | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUserState] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    if (!getToken()) {
      setUserState(null)
      setLoading(false)
      return
    }
    try {
      const { data } = await api.get<User>("/users/me")
      setUserState(data)
    } catch {
      setToken(null)
      setUserState(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const login = useCallback(async (email: string, password: string) => {
    const { data } = await api.post("/auth/login-json", { email, password })
    setToken(data.access_token)
    setUserState(data.user)
    return data.user as User
  }, [])

  const register = useCallback(async (payload: Record<string, unknown>) => {
    const { data } = await api.post("/auth/register", payload)
    return data as Record<string, unknown>
  }, [])

  const logout = useCallback(() => {
    setToken(null)
    setUserState(null)
    window.location.href = "/"
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, register, logout, refresh, setUser: setUserState }),
    [user, loading, login, register, logout, refresh],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error("useAuth must be used within AuthProvider")
  return ctx
}
