// Кто вошёл и какие у него права. Права обновляются сами: каждые 30 секунд,
// при возвращении в приложение и при переходе между экранами (см. Layout).
import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api } from '../services/api'
import { useI18n } from './useI18n'
import { useToast } from './useToast'

const AuthContext = createContext(null)
const REFRESH_MS = 30_000

export function AuthProvider({ children }) {
  const { t } = useI18n()
  const toast = useToast()
  const [state, setState] = useState({ loading: true, me: null, needsSetup: false })
  const [notice, setNotice] = useState(null) // код причины выхода: outside_shift, access_disabled…
  const lastPerms = useRef(null)

  const applyMe = useCallback(
    (me) => {
      const key = me.user.permissions.join(',')
      if (lastPerms.current !== null && lastPerms.current !== key) toast(t('auth.access_changed'))
      lastPerms.current = key
      setNotice(null)
      setState({ loading: false, me, needsSetup: false })
    },
    [t, toast],
  )

  const refresh = useCallback(async () => {
    try {
      applyMe(await api.get('/auth/me'))
    } catch (error) {
      if (error.status !== 401) return // сеть пропала — оставляем как есть
      lastPerms.current = null
      const { needs_setup } = await api.get('/auth/setup-status').catch(() => ({ needs_setup: false }))
      setState({ loading: false, me: null, needsSetup: needs_setup })
    }
  }, [applyMe])

  useEffect(() => {
    refresh()
  }, [refresh])

  // Сервер сказал «вход больше не действует» — показываем причину на экране входа.
  useEffect(() => {
    const onEnded = (e) => {
      setNotice(e.detail)
      lastPerms.current = null
      setState((s) => ({ ...s, me: null }))
    }
    window.addEventListener('session-ended', onEnded)
    return () => window.removeEventListener('session-ended', onEnded)
  }, [])

  const loggedIn = Boolean(state.me)
  useEffect(() => {
    if (!loggedIn) return
    const timer = setInterval(refresh, REFRESH_MS)
    const onVisible = () => document.visibilityState === 'visible' && refresh()
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [loggedIn, refresh])

  // Живые права: сервер сам сообщает «доступ изменился» через WebSocket — кнопки обновляются сразу.
  // Если связь оборвалась — переподключаемся (2 с, 4 с … не реже раза в 30 с). Проверка раз в 30 с остаётся запасной.
  const refreshRef = useRef(refresh)
  useEffect(() => {
    refreshRef.current = refresh
  }, [refresh])

  useEffect(() => {
    if (!loggedIn) return
    let socket = null
    let ping = null
    let retry = null
    let delay = 2000
    let stopped = false

    const connect = () => {
      const scheme = window.location.protocol === 'https:' ? 'wss' : 'ws'
      socket = new WebSocket(`${scheme}://${window.location.host}/api/ws`)
      socket.onopen = () => {
        delay = 2000
        ping = setInterval(() => socket.readyState === WebSocket.OPEN && socket.send('ping'), 25_000)
      }
      socket.onmessage = (event) => {
        try {
          if (JSON.parse(event.data).type === 'access_changed') refreshRef.current()
        } catch {
          // не наше сообщение — пропускаем
        }
      }
      socket.onclose = (event) => {
        clearInterval(ping)
        if (stopped) return
        if (event.code === 4401) return refreshRef.current() // вход больше не действует — refresh покажет экран входа
        retry = setTimeout(connect, delay)
        delay = Math.min(delay * 2, 30_000)
      }
    }
    connect()
    return () => {
      stopped = true
      clearInterval(ping)
      clearTimeout(retry)
      socket?.close()
    }
  }, [loggedIn])

  const login = async (login, password) => applyMe(await api.post('/auth/login', { login, password }))
  const setup = async (data) => applyMe(await api.post('/auth/setup', data))
  // Регистрация новой чайханы с сайта — сразу вход
  const signup = async (data) => applyMe(await api.post('/public/signup', data))
  const logout = async () => {
    await api.post('/auth/logout').catch(() => {})
    lastPerms.current = null
    setState({ loading: false, me: null, needsSetup: false })
  }

  const permissions = state.me?.user.permissions ?? []
  // «platform» — не галочка, а отметка хозяина программы (панель всех чайхан)
  const can = (permission) => (permission === 'platform' ? Boolean(state.me?.platform_admin) : permissions.includes(permission))

  return (
    <AuthContext.Provider value={{ ...state, notice, refresh, login, setup, signup, logout, can }}>
      {children}
    </AuthContext.Provider>
  )
}

export const useAuth = () => useContext(AuthContext)
