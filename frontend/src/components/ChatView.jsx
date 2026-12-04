// Чат как в мессенджере: пузырьки (свои справа, зелёные), дни, фото, поле ввода внизу.
// Новые сообщения подгружаются каждые 5 секунд, пока чат открыт.
import { useCallback, useEffect, useRef, useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { compressPhoto } from '../services/photo'
import Icon from './Icon'

const BASE = process.env.NEXT_PUBLIC_API_URL || ''
const time = (iso) => new Date(iso).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
const dayKey = (iso) => new Date(iso).toDateString()

function dayLabel(iso, t) {
  const d = new Date(iso)
  const today = new Date()
  const yesterday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1)
  if (d.toDateString() === today.toDateString()) return t('chat.today')
  if (d.toDateString() === yesterday.toDateString()) return t('chat.yesterday')
  return d.toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
}

export default function ChatView({ url, photoUrl, mineIsAdmin, peerName, peerNote }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [messages, setMessages] = useState(null)
  const [text, setText] = useState('')
  const [photo, setPhoto] = useState(null) // выбранное фото (ещё не отправлено)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [zoom, setZoom] = useState(null) // открытое на весь экран фото
  const lastId = useRef(0)
  const stick = useRef(true) // пользователь внизу ленты — держим его внизу, когда приходит новое

  const toEnd = useCallback(() => {
    if (stick.current) window.scrollTo({ top: document.documentElement.scrollHeight })
  }, [])

  useEffect(() => {
    const onScroll = () => {
      stick.current = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 160
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const load = useCallback(() => api.get(url).then((rows) => {
    setMessages(rows)
    window.dispatchEvent(new Event('unread-changed')) // открыли — значок 🔔 обновится сразу
    const last = rows.at(-1)?.id ?? 0
    if (last !== lastId.current) {
      if (lastId.current === 0) stick.current = true // первый раз — сразу к последнему сообщению
      lastId.current = last
      setTimeout(toEnd, 80) // после того как страница отрисуется (каркас сначала поднимает её наверх)
    }
  }).catch(setError), [url, toEnd])

  useEffect(() => {
    load()
    const timer = setInterval(load, 5000)
    return () => clearInterval(timer)
  }, [load])

  const pick = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    try { setPhoto(await compressPhoto(file)) } catch { setError({ code: 'photo_invalid' }) }
  }

  const send = async (e) => {
    e.preventDefault()
    if (busy || (!text.trim() && !photo)) return
    setBusy(true)
    setError(null)
    try {
      await api.post(url, { text: text.trim(), photo })
      setText('')
      setPhoto(null)
      stick.current = true
      await load()
    } catch (err) { setError(err) }
    setBusy(false)
  }

  const onKey = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && window.matchMedia('(pointer: fine)').matches) send(e) // на компьютере Enter — отправить
  }

  return (
    <div className="chat">
      <div className="chat-peer">
        <span className="chat-avatar">{peerName.charAt(0).toUpperCase()}</span>
        <div className="grow">
          <strong>{peerName}</strong>
          {peerNote && <div className="muted small">{peerNote}</div>}
        </div>
      </div>

      <div className="chat-feed">
        {messages === null && !error && <p className="muted center-text">{t('common.loading')}</p>}
        {messages?.length === 0 && (
          <div className="chat-empty">
            <Icon name="chat" size={34} />
            <p>{t('chat.empty')}</p>
          </div>
        )}
        {messages?.map((m, i) => {
          const mine = m.from_admin === mineIsAdmin
          const newDay = i === 0 || dayKey(messages[i - 1].created_at) !== dayKey(m.created_at)
          return (
            <div key={m.id} className="chat-item">
              {newDay && <div className="chat-day"><span>{dayLabel(m.created_at, t)}</span></div>}
              <div className={`bubble ${mine ? 'bubble-mine' : 'bubble-theirs'}${m.has_photo && !m.text ? ' bubble-photo' : ''}`}>
                {!mine && mineIsAdmin && <div className="bubble-name">{m.author_name}</div>}
                {m.has_photo && (
                  <button type="button" className="bubble-img" onClick={() => setZoom(`${BASE}/api${photoUrl(m.id)}`)}>
                    <img src={`${BASE}/api${photoUrl(m.id)}`} alt={t('chat.photo')} onLoad={toEnd} />
                  </button>
                )}
                {m.text && <span className="bubble-text">{m.text}</span>}
                <span className="bubble-time">
                  {time(m.created_at)}
                  {mine && <span className={m.read ? 'ticks read' : 'ticks'}>{m.read ? '✓✓' : '✓'}</span>}
                </span>
              </div>
            </div>
          )
        })}
      </div>

      <form className="chat-bar" onSubmit={send}>
        {error && <p className="chat-error" role="alert">{errorText(error)}</p>}
        {photo && (
          <div className="chat-preview">
            <img src={photo} alt={t('chat.photo')} />
            <button type="button" aria-label={t('common.cancel')} onClick={() => setPhoto(null)}><Icon name="close" size={16} /></button>
          </div>
        )}
        <div className="chat-bar-row">
          <label className="chat-attach" aria-label={t('chat.attach')}>
            <input type="file" accept="image/*" onChange={pick} hidden />
            <Icon name="attach" />
          </label>
          <textarea rows={1} maxLength={2000} value={text} placeholder={t('chat.placeholder')}
            onChange={(e) => setText(e.target.value)} onKeyDown={onKey} />
          <button className="chat-send" aria-label={t('chat.send')} disabled={busy || (!text.trim() && !photo)}>
            <Icon name="send" size={20} />
          </button>
        </div>
      </form>

      {zoom && (
        <button type="button" className="chat-zoom" onClick={() => setZoom(null)} aria-label={t('common.close')}>
          <img src={zoom} alt={t('chat.photo')} />
        </button>
      )}
    </div>
  )
}
