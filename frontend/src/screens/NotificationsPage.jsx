// «Уведомления» (колокольчик в шапке): объявления от администратора программы, новые сверху.
import { useEffect, useState } from 'react'
import Link from 'next/link'
import Icon from '../components/Icon'
import NoticeCard from '../components/NoticeCard'
import { useAuth } from '../hooks/useAuth'
import { REMINDERS_SEEN, remindersKey } from '../hooks/useUnread'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'

const BASE = process.env.NEXT_PUBLIC_API_URL || ''
const ICONS = { low_stock: '📦', guest_debt: '🧾', shift_open: '🧮', salary: '💼', table_long: '⏱', qr_waiting: '📱', booking_soon: '📅', access_until: '⏳' }

export default function NotificationsPage() {
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const canMessages = can('users')
  const [items, setItems] = useState(null)
  const [reminders, setReminders] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    api.get('/notifications/reminders').then((r) => {
      setReminders(r)
      localStorage.setItem(REMINDERS_SEEN, remindersKey(r)) // открыли 🔔 — эти напоминания прочитаны
      window.dispatchEvent(new Event('unread-changed'))
    }).catch(() => setReminders([]))
    if (!canMessages) { setItems([]); return }
    api.get('/notifications').then((r) => { setItems(r); window.dispatchEvent(new Event('unread-changed')) }).catch(setError)
  }, [canMessages])

  if (!items || !reminders) return error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>
  return (
    <section className="stack">
      {!canMessages && reminders.length === 0 && (
        <div className="card notice-empty">
          <Icon name="bell" size={34} />
          <p>{t('remind.empty')}</p>
        </div>
      )}
      {reminders.length > 0 && (
        <div className="card list reminders">
          <h2 className="list-title">{t('remind.title')}</h2>
          {reminders.map((r) => (
            <Link key={r.kind} href={r.link} className={`list-row reminder reminder-${r.level}`}>
              <span className="reminder-icon" aria-hidden="true">{ICONS[r.kind] ?? '•'}</span>
              <span className="grow">
                <strong>{t(`remind.${r.kind}`, { n: r.n })}</strong>
                {r.names.length > 0 && <span className="muted small block">{(lang === 'tj' && r.names_tj.length ? r.names_tj : r.names).join(', ')}{r.n > r.names.length ? '…' : ''}</span>}
              </span>
              <Icon name="chevron" size={18} />
            </Link>
          ))}
        </div>
      )}
      {!canMessages ? null : items.length === 0 ? (
        <div className="card notice-empty">
          <Icon name="bell" size={34} />
          <p>{t('notif.empty')}</p>
        </div>
      ) : items.map((n) => (
        <NoticeCard key={n.id} text={n.text} link={n.link} createdAt={n.created_at} isNew={!n.read}
          photo={n.has_photo ? `${BASE}/api/notifications/${n.id}/photo` : null} />
      ))}
      {canMessages && <Link href="/chat" className="card notice-chat">
        <span className="notice-icon"><Icon name="chat" size={18} /></span>
        <span className="grow"><strong>{t('chat.support')}</strong><span className="muted small block">{t('chat.support_note')}</span></span>
        <Icon name="chevron" size={18} />
      </Link>}
    </section>
  )
}
