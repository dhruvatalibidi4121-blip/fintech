import axios from "axios"

const baseURL = import.meta.env.VITE_API_URL || "/api"

export const api = axios.create({ baseURL, timeout: 60000 })

const TOKEN_KEY = "gramsetu_token"

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

api.interceptors.request.use((config) => {
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  (res) => res,
  (error) => {
    if (error.response?.status === 401) {
      const onAuthPage = window.location.pathname.startsWith("/login") || window.location.pathname.startsWith("/register")
      if (!onAuthPage) {
        setToken(null)
        window.location.href = "/login"
      }
    }
    return Promise.reject(error)
  },
)

export function apiError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data
    const structured = data?.error
    if (structured && typeof structured.message === "string") {
      const ref = structured.request_id ? ` (ref: ${structured.request_id})` : ""
      return `${structured.message}${ref}`
    }
    const detail = data?.detail
    if (typeof detail === "string") return detail
    if (Array.isArray(detail)) return detail.map((d) => d.msg).join(", ")
    if (error.code === "ERR_NETWORK") return "Network error — is the backend running?"
    if (error.code === "ECONNABORTED") return "Request timed out. Please try again."
    return error.message
  }
  return "Something went wrong"
}
