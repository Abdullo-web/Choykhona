// «Кухня»: экран повара на планшете. Заказы приходят сами (касса, столы, QR после «Принять»).
// Повар нажимает «Начать готовить», потом «Готово». Таймер краснеет, если заказ ждёт больше 20 минут.
// Новые заказы — со звуком (браузер разрешает звук только после первого нажатия, поэтому кнопка «Включить звук»).
import { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../components/Icon'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

const POLL_MS = 5000
const time = (iso) => new Date(iso).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })

function beep(ctx) {
  // Два коротких сигнала — слышно на шумной кухне
  ;[0, 0.25].forEach((start) => {
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.frequency.value = 880
    gain.gain.setValueAtTime(0.0001, ctx.currentTime + start)
    gain.gain.exponentialRampToValueAtTime(0.4, ctx.currentTime + start + 0.02)
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + start + 0.18)
    osc.connect(gain).connect(ctx.destination)
    osc.start(ctx.currentTime + start)
    osc.stop(ctx.currentTime + start + 0.2)
  })
}

function Ticket({ ticket, minutes, busy, onStatus }) {
  const { t, localName } = useI18n()
  const isNew = ticket.status === 'new'
  const tone = minutes >= 20 ? 'late' : minutes >= 10 ? 'warn' : 'ok'
  const title = ticket.label || t(`kitchen.source_${ticket.source}`)
  return (
    <article className={`kds-ticket${isNew ? ' is-new' : ''}${tone === 'late' ? ' is-late' : ''}`}>
      <header className="kds-head">
        <div>
          <h2>{title}</h2>
          <span className="kds-meta">
            №{ticket.number} · {t(`kitchen.source_${ticket.source}`)}{ticket.author_name ? ` · ${ticket.author_name}` : ''}
          </span>
        </div>
        <span className={`kds-timer tone-${tone}`}>{t('kitchen.minutes', { n: minutes })}</span>
      </header>
      <ul className="kds-items">
        {ticket.items.map((item, i) => (
          <li key={i}>
            <span className="kds-qty">{item.half ? `½×${item.qty}` : item.qty}</span>
            <span className="kds-name">
              {localName(item)}
              {item.note && <small>{item.note}</small>}
            </span>
          </li>
        ))}
      </ul>
      {ticket.note && <p className="kds-note">{ticket.note}</p>}
      {isNew ? (
        <button type="button" className="kds-btn start" disabled={busy} onClick={() => onStatus(ticket, 'cooking')}>
          {t('kitchen.start')}
        </button>
      ) : (
        <button type="button" className="kds-btn done" disabled={busy} onClick={() => onStatus(ticket, 'ready')}>
          <Icon name="check" size={22} /> {t('kitchen.ready')}
        </button>
      )}
    </article>
  )
}

export default function KitchenPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [data, setData] = useState(null)
  const [offset, setOffset] = useState(0) // разница часов планшета и сервера
  const [now, setNow] = useState(Date.now())
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(false)
  const [soundOn, setSoundOn] = useState(false)
  const audio = useRef(null)
  const known = useRef(null) // id тикетов, которые уже видели — чтобы пищать только на новые

  const load = useCallback(async () => {
    try {
      const res = await api.get('/kitchen')
      setOffset(new Date(res.now).getTime() - Date.now())
      const ids = new Set(res.tickets.map((x) => x.id))
      if (known.current && audio.current && res.tickets.some((x) => x.status === 'new' && !known.current.has(x.id))) {
        beep(audio.current)
      }
      known.current = ids
      setData(res)
      setError(false)
    } catch {
      setError(true) // нет связи — покажем полосу, но старые заказы оставим на экране
    }
  }, [])

  useEffect(() => {
    load()
    const poll = setInterval(load, POLL_MS)
    const tick = setInterval(() => setNow(Date.now()), 15000)
    return () => { clearInterval(poll); clearInterval(tick) }
  }, [load])

  const enableSound = () => {
    const Ctx = window.AudioContext || window.webkitAudioContext
    if (!Ctx) return
    audio.current = audio.current || new Ctx()
    audio.current.resume()
    beep(audio.current)
    setSoundOn(true)
  }

  const fullscreen = () => {
    if (document.fullscreenElement) document.exitFullscreen?.()
    else document.documentElement.requestFullscreen?.().catch(() => {})
  }

  const setStatus = async (ticket, status) => {
    setBusy(ticket.id)
    try {
      await api.post(`/kitchen/${ticket.id}/status`, { status })
      await load()
    } catch (err) {
      toast(errorText(err))
    } finally {
      setBusy(null)
    }
  }

  const minutesOf = (ticket) => Math.max(0, Math.floor((now + offset - new Date(ticket.created_at).getTime()) / 60000))

  if (!data) return <p className="center muted">{error ? t('kitchen.offline') : t('common.loading')}</p>

  // Самые долгие — первыми (сервер уже отдаёт по времени заказа)
  const newCount = data.tickets.filter((x) => x.status === 'new').length
  const cookCount = data.tickets.length - newCount

  return (
    <div className="kds">
      <div className="kds-bar">
        <span className="kds-pill lime">{t('kitchen.new_count', { n: newCount })}</span>
        <span className="kds-pill">{t('kitchen.cooking_count', { n: cookCount })}</span>
        <span className="grow" />
        {!soundOn && (
          <button type="button" className="kds-tool" onClick={enableSound}>
            <Icon name="bell" size={18} /> {t('kitchen.sound_on')}
          </button>
        )}
        <button type="button" className="kds-tool" onClick={fullscreen}>{t('kitchen.fullscreen')}</button>
      </div>

      {error && <p className="kds-offline">{t('kitchen.offline')}</p>}

      {data.tickets.length === 0 ? (
        <div className="kds-empty">
          <Icon name="pot" size={48} />
          <p>{t('kitchen.empty')}</p>
        </div>
      ) : (
        <div className="kds-grid">
          {data.tickets.map((ticket) => (
            <Ticket key={ticket.id} ticket={ticket} minutes={minutesOf(ticket)} busy={busy === ticket.id} onStatus={setStatus} />
          ))}
        </div>
      )}

      {data.ready.length > 0 && (
        <div className="kds-ready">
          <span className="muted">{t('kitchen.given')}</span>
          {data.ready.map((ticket) => (
            <button key={ticket.id} type="button" className="kds-chip" disabled={busy === ticket.id}
              onClick={() => setStatus(ticket, 'cooking')} title={t('kitchen.undo_hint')}>
              {ticket.label || t(`kitchen.source_${ticket.source}`)} · №{ticket.number} · {time(ticket.ready_at)} · {t('kitchen.undo')}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
