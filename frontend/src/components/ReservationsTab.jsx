// «Столы → Брони»: брони на выбранный день, «+ Бронь», «Гости пришли», «Не пришли», «Отменить».
import { useCallback, useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatDirams, parseMoney } from '../services/format'
import Sheet from './Sheet'

const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const hhmm = (s) => new Date(s).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
const METHODS = ['cash', 'alif', 'dc', 'km', 'other']

function ReservationSheet({ day, tables, initial, onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [form, setForm] = useState(() => ({
    name: initial?.name ?? '', phone: initial?.phone ?? '', guests: initial?.guests ?? '',
    date: day, time: initial ? hhmm(initial.starts_at) : '19:00', minutes: initial?.minutes ?? 120,
    table_id: initial?.table_id ?? '', prepay: '', prepay_method: 'cash', comment: initial?.comment ?? '',
  }))
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const save = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    const body = {
      name: form.name, phone: form.phone, guests: form.guests ? Number(form.guests) : null,
      starts_at: new Date(`${form.date}T${form.time}:00`).toISOString(), minutes: Number(form.minutes),
      table_id: form.table_id ? Number(form.table_id) : null, prepay: parseMoney(form.prepay) ?? 0,
      prepay_method: form.prepay_method, comment: form.comment,
    }
    try {
      if (initial) await api.put(`/reservations/${initial.id}`, body)
      else await api.post('/reservations', body)
      onSaved()
    } catch (err) { setError(err); setBusy(false) }
  }
  return (
    <Sheet title={t(initial ? 'booking.edit' : 'booking.new')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <div className="grid-2">
          <label className="field">{t('booking.name')}<input required maxLength={80} value={form.name} onChange={set('name')} /></label>
          <label className="field">{t('booking.phone')}<input type="tel" maxLength={30} value={form.phone} onChange={set('phone')} placeholder="+992 …" /></label>
        </div>
        <div className="grid-3">
          <label className="field">{t('booking.date')}<input type="date" required value={form.date} onChange={set('date')} /></label>
          <label className="field">{t('booking.time')}<input type="time" required value={form.time} onChange={set('time')} /></label>
          <label className="field">{t('booking.guests')}<input inputMode="numeric" value={form.guests} onChange={(e) => setForm({ ...form, guests: e.target.value.replace(/\D/g, '') })} /></label>
        </div>
        <div className="grid-2">
          <label className="field">{t('booking.table')}
            <select value={form.table_id} onChange={set('table_id')}>
              <option value="">{t('booking.no_table')}</option>
              {tables.map((tb) => <option key={tb.id} value={tb.id}>{tb.name}</option>)}
            </select>
          </label>
          <label className="field">{t('booking.duration')}
            <select value={form.minutes} onChange={set('minutes')}>
              {[60, 90, 120, 180, 240, 360].map((m) => <option key={m} value={m}>{m < 60 ? m : `${m / 60} ${t('booking.h')}`}</option>)}
            </select>
          </label>
        </div>
        {!initial && (
          <div className="grid-2">
            <label className="field">{t('booking.prepay')}<input inputMode="decimal" placeholder="0" value={form.prepay} onChange={set('prepay')} /></label>
            <label className="field">{t('money.how_paid_in')}
              <select value={form.prepay_method} onChange={set('prepay_method')}>
                {METHODS.map((m) => <option key={m} value={m}>{t(`methods.${m}`)}</option>)}
              </select>
            </label>
          </div>
        )}
        <label className="field">{t('money.comment')}<input maxLength={200} value={form.comment} onChange={set('comment')} placeholder={t('booking.comment_example')} /></label>
        {error && <p className="alert" role="alert">{error.code === 'table_reserved' ? t('booking.clash', { name: error.data?.name, time: error.data?.time }) : errorText(error)}</p>}
        <button className="primary big" disabled={busy}>{t('common.save')}</button>
      </form>
    </Sheet>
  )
}

export default function ReservationsTab({ tables, onSeated }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [day, setDay] = useState(() => iso(new Date()))
  const [rows, setRows] = useState(null)
  const [sheet, setSheet] = useState(null) // 'new' | бронь
  const [error, setError] = useState(null)
  const load = useCallback(() => api.get(`/reservations?day=${day}`).then(setRows).catch(setError), [day])
  useEffect(() => { load() }, [load])
  const shift = (n) => { const d = new Date(`${day}T12:00:00`); d.setDate(d.getDate() + n); setDay(iso(d)) }
  const status = async (r, s, extra = {}) => {
    try {
      await api.post(`/reservations/${r.id}/status`, { status: s, ...extra })
      // Гости пришли — сразу открываем их стол со счётом
      if (s === 'seated' && r.table_id) {
        try { await api.post(`/tables/${r.table_id}/open`, { guests_count: r.guests }); toast(t('booking.table_opened', { table: r.table_name })) } catch { toast(t('booking.s_seated')) }
        onSeated?.()
      } else toast(t(`booking.s_${s}`))
      load()
    } catch (err) { setError(err) }
  }
  const cancel = (r) => {
    if (!window.confirm(t('booking.cancel_confirm_short', { name: r.name }))) return
    const refund = r.prepay > 0 && window.confirm(t('booking.refund_q', { sum: formatDirams(r.prepay) }))
    status(r, 'cancelled', { refund })
  }
  const label = new Date(`${day}T12:00:00`).toLocaleDateString('ru-RU', { weekday: 'long', day: 'numeric', month: 'long' })
  return (
    <div className="stack">
      <div className="day-switch">
        <button type="button" className="round-btn" aria-label="−" onClick={() => shift(-1)}>‹</button>
        <strong className="grow center-text day-switch-label">{label}</strong>
        <button type="button" className="round-btn" aria-label="+" onClick={() => shift(1)}>›</button>
      </div>
      <button type="button" className="primary" onClick={() => setSheet('new')}>+ {t('booking.new')}</button>
      {error && <p className="alert">{errorText(error)}</p>}
      {rows?.length === 0 && <p className="card muted center-text">{t('booking.empty')}</p>}
      {rows?.map((r) => (
        <article key={r.id} className={`card booking booking-${r.status}`}>
          <div className="booking-time"><strong className="num">{hhmm(r.starts_at)}</strong><span className="muted small">{r.minutes / 60} {t('booking.h')}</span></div>
          <div className="grow">
            <strong>{r.name}</strong>{r.guests ? <span className="muted"> · {r.guests} 👤</span> : null}
            <div className="muted small">{[r.table_name ?? t('booking.no_table'), r.phone, r.prepay ? `${t('booking.prepay_short')} ${formatDirams(r.prepay)}` : null, r.comment].filter(Boolean).join(' · ')}</div>
            <span className={`badge booking-badge-${r.status}`}>{t(`booking.st_${r.status}`)}</span>
            {r.status === 'booked' && (
              <div className="booking-actions">
                <button type="button" className="primary small-btn" onClick={() => status(r, 'seated')}>{t('booking.seated')}</button>
                <button type="button" className="small-btn" onClick={() => setSheet(r)}>{t('booking.edit_short')}</button>
                <button type="button" className="small-btn" onClick={() => status(r, 'no_show')}>{t('booking.no_show')}</button>
                <button type="button" className="small-btn danger" onClick={() => cancel(r)}>{t('booking.cancel')}</button>
              </div>
            )}
          </div>
        </article>
      ))}
      {sheet && <ReservationSheet day={day} tables={tables} initial={sheet === 'new' ? null : sheet}
        onClose={() => setSheet(null)} onSaved={() => { setSheet(null); toast(t('common.saved')); load() }} />}
    </div>
  )
}
