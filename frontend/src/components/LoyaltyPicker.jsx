// «Карта гостя» в окне «Чек»: найти по 6 цифрам, имени или телефону, отсканировать QR или выдать новую.
// Сразу видно, сколько штампов добавит этот чек.
import { useCallback, useEffect, useState } from 'react'
import { useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import Icon from './Icon'
import { canScan, NewCardSheet, num, QrScanner } from './LoyaltySheets'

export default function LoyaltyPicker({ lines, staff, card, onChange }) {
  const { t, localName } = useI18n()
  const [programs, setPrograms] = useState(null)
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [found, setFound] = useState([])
  const [scanning, setScanning] = useState(false)
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.get('/loyalty/programs').then(setPrograms).catch(() => setPrograms([]))
  }, [])

  useEffect(() => {
    if (!open || q.trim().length < 2) return setFound([])
    const timer = setTimeout(() => {
      api.get(`/loyalty/cards?q=${encodeURIComponent(q.trim())}`).then(setFound).catch(() => setFound([]))
    }, 250)
    return () => clearTimeout(timer)
  }, [q, open])

  const pick = (c) => {
    onChange(c)
    setOpen(false)
    setQ('')
    setError(null)
  }

  const onScan = useCallback((text) => {
    setScanning(false)
    const token = text.trim().replace(/\/+$/, '').split('/').pop()
    api.get(`/loyalty/cards/by-token/${encodeURIComponent(token)}`).then(pick).catch(() => setError(t('errors.card_not_found')))
  }, [t]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!programs || !programs.some((p) => p.is_active) || staff) return null

  if (card) {
    const program = programs.find((p) => p.id === card.program_id)
    const ids = new Set(program?.dishes.map((d) => d.id) ?? [])
    const added = lines.reduce((s, l) => s + (ids.has(l.dish.id) ? l.qty * (l.half ? 0.5 : 1) : 0), 0)
    return (
      <div className="loyalty-chosen">
        <div className={`avatar lc-avatar lc-theme-${card.theme}`}>{card.name.charAt(0).toUpperCase()}</div>
        <div className="grow">
          <strong className="ellipsis block">{card.name}</strong>
          <span className="muted small">
            {program && localName(program)} · {num(card.stamps)}/{card.stamps_needed}
            {added > 0 ? <strong className="tone-income"> +{num(added)}</strong> : ` · ${t('loyalty.no_stamp_dishes')}`}
          </span>
        </div>
        <button type="button" className="icon-button" aria-label={t('loyalty.remove_card')} onClick={() => onChange(null)}>
          <Icon name="close" size={18} />
        </button>
      </div>
    )
  }

  return (
    <div className="stack-tight">
      {!open ? (
        <button type="button" className="dashed" onClick={() => setOpen(true)}>🎴 {t('loyalty.guest_card')}</button>
      ) : (
        <div className="card stack-tight loyalty-search">
          <div className="search-row">
            <div className="search">
              <Icon name="search" size={18} />
              <input type="search" value={q} autoFocus placeholder={t('loyalty.search_short')} onChange={(e) => setQ(e.target.value)} />
            </div>
            {canScan() && (
              <button type="button" className="icon-button bordered-icon" aria-label={t('loyalty.scan')} onClick={() => setScanning(true)}>
                <Icon name="qr" />
              </button>
            )}
          </div>
          {found.map((c) => (
            <button key={c.id} type="button" className="list-row compact" onClick={() => pick(c)}>
              <div className={`avatar lc-avatar lc-theme-${c.theme}`}>{c.name.charAt(0).toUpperCase()}</div>
              <div className="grow">
                <strong className="ellipsis block">{c.name}</strong>
                <span className="muted small">№ {c.code}{c.phone && ` · ${c.phone}`}</span>
              </div>
              <span className="num small">{num(c.stamps)}/{c.stamps_needed}</span>
            </button>
          ))}
          {q.trim().length >= 2 && found.length === 0 && <p className="muted small">{t('loyalty.not_found')}</p>}
          {error && <p className="alert">{error}</p>}
          <div className="grid-2">
            <button type="button" onClick={() => { setOpen(false); setQ('') }}>{t('common.cancel')}</button>
            <button type="button" onClick={() => setCreating(true)}>{t('loyalty.new_card_short')}</button>
          </div>
        </div>
      )}
      {scanning && <QrScanner onResult={onScan} onClose={() => setScanning(false)} />}
      {creating && <NewCardSheet programs={programs} onClose={() => setCreating(false)} onCreated={pick} />}
    </div>
  )
}
