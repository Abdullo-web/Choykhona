// Сколько новых уведомлений и сообщений в чате. Проверяем при смене экрана и раз в 30 секунд.
import { useEffect, useState } from 'react'
import { usePathname } from 'next/navigation'
import { api } from '../services/api'

export const REMINDERS_SEEN = 'remindersSeen'
export const remindersKey = (items) => items.map((r) => `${r.kind}:${r.key || r.n}`).join('|') // как reminders.key на сервере

export function useUnread(url, enabled = true) {
  const pathname = usePathname()
  const [unread, setUnread] = useState({ notices: 0, chat: 0, reminders: 0 })
  useEffect(() => {
    if (!enabled) return undefined
    let alive = true
    const load = () => api.get(url).then((r) => {
      if (!alive) return
      // напоминания, которые человек уже видел на странице 🔔, не считаем, пока не появится что-то новое
      const seen = localStorage.getItem(REMINDERS_SEEN)
      setUnread(r.reminders_key && r.reminders_key === seen ? { ...r, reminders: 0 } : r)
    }).catch(() => {})
    load()
    const timer = setInterval(load, 30000)
    window.addEventListener('unread-changed', load)
    return () => { alive = false; clearInterval(timer); window.removeEventListener('unread-changed', load) }
  }, [url, enabled, pathname])
  return unread
}
