// Сколько новых уведомлений и сообщений в чате. Проверяем при смене экрана и раз в 30 секунд.
import { useEffect, useState } from 'react'
import { usePathname } from 'next/navigation'
import { api } from '../services/api'

export function useUnread(url, enabled = true) {
  const pathname = usePathname()
  const [unread, setUnread] = useState({ notices: 0, chat: 0, reminders: 0 })
  useEffect(() => {
    if (!enabled) return undefined
    let alive = true
    const load = () => api.get(url).then((r) => alive && setUnread(r)).catch(() => {})
    load()
    const timer = setInterval(load, 30000)
    window.addEventListener('unread-changed', load)
    return () => { alive = false; clearInterval(timer); window.removeEventListener('unread-changed', load) }
  }, [url, enabled, pathname])
  return unread
}
