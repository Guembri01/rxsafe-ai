import { create } from 'zustand'
import { User } from '../api/types'
import api from '../api/client'

interface AuthState {
  user: User | null
  token: string | null
  isAuthenticated: boolean
  login: (email: string, password: string) => Promise<void>
  register: (data: RegisterData) => Promise<void>
  logout: () => void
  loadUser: () => Promise<void>
}

interface RegisterData {
  email: string
  password: string
  full_name: string
  role: string
  npi?: string
  institution?: string
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: localStorage.getItem('rxsafe_token'),
  isAuthenticated: !!localStorage.getItem('rxsafe_token'),

  login: async (email, password) => {
    const res = await api.post('/auth/login', { email, password })
    const { access_token, user } = res.data
    localStorage.setItem('rxsafe_token', access_token)
    set({ token: access_token, user, isAuthenticated: true })
  },

  register: async (data) => {
    const res = await api.post('/auth/register', data)
    const { access_token, user } = res.data
    localStorage.setItem('rxsafe_token', access_token)
    set({ token: access_token, user, isAuthenticated: true })
  },

  logout: () => {
    localStorage.removeItem('rxsafe_token')
    set({ token: null, user: null, isAuthenticated: false })
  },

  loadUser: async () => {
    try {
      const res = await api.get('/auth/me')
      set({ user: res.data, isAuthenticated: true })
    } catch {
      localStorage.removeItem('rxsafe_token')
      set({ token: null, user: null, isAuthenticated: false })
    }
  },
}))
