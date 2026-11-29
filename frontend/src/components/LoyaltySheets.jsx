// Окна раздела «Карты гостей»: вид карты (блюда за штамп, подарок, цвет), новая карта гостя,
// карта гостя (штампы, подарок, история), QR для стойки (печать), сканер QR.
import { useEffect, useRef, useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatDateTime } from '../services/format'
import { SECTIONS } from './DishSheet'
import Icon from './Icon'
import LoyaltyCard3D, { QrSvg, THEMES } from './LoyaltyCard3D'
import Sheet from './Sheet'

export const cardUrl = (token) => `${window.location.origin}/c/${token}`
export const joinUrl = (token) => `${window.location.origin}/join/${token}`
export const num = (n) => String(n).replace('.', ',')

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    return false
  }
}

// ---------- Вид карты ----------
export function ProgramSheet({ program, tenantName, onClose, onSaved }) {
  const { t, localName, lang } = useI18n()
  const errorText = useErrorText()
  const [dishes, setDishes] = useState(null)
  const [section, setSection] = useState('all')
  const [form, setForm] = useState(() => ({
    name_ru: program?.name_ru ?? '', name_tj: program?.name_tj ?? '', stamps_needed: program?.stamps_needed ?? 6,
    reward_ru: program?.reward_ru ?? '', reward_tj: program?.reward_tj ?? '',
    reward_dish_id: program?.reward_dish?.id ?? '', theme: program?.theme ?? 'cobalt',
    dish_ids: new Set(program?.dishes.map((d) => d.id) ?? []), is_active: program?.is_active ?? true,
  }))
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (patch) => setForm((f) => ({ ...f, ...patch }))

  useEffect(() => {
    api.get('/menu/dishes').then(setDishes).catch(setError)
  }, [])

  const toggle = (id) => setForm((f) => {
    const next = new Set(f.dish_ids)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    return { ...f, dish_ids: next }
  })

  const save = async (e) => {
    e.preventDefault()
    if (!form.dish_ids.size) return setError({ code: 'loyalty_no_dishes' })
    setBusy(true)
    setError(null)
    try {
      const body = { ...form, dish_ids: [...form.dish_ids], reward_dish_id: form.reward_dish_id ? Number(form.reward_dish_id) : null }
      await (program ? api.put(`/loyalty/programs/${program.id}`, body) : api.post('/loyalty/programs', body))
      onSaved()
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  const used = SECTIONS.filter((s) => dishes?.some((d) => d.section === s))
  const visible = (dishes ?? []).filter((d) => section === 'all' || d.section === section)
  const name = lang === 'tj' ? form.name_tj || form.name_ru : form.name_ru
  const reward = lang === 'tj' ? form.reward_tj || form.reward_ru : form.reward_ru

  return (
    <Sheet title={t(program ? 'loyalty.edit_program' : 'loyalty.new_program')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <LoyaltyCard3D tenantName={tenantName} programName={name} reward={reward} needed={form.stamps_needed}
          stamps={Math.min(2, form.stamps_needed - 1)} guestName={t('loyalty.preview_guest')} theme={form.theme} flippable={false} />

        <div className="theme-picker" role="group" aria-label={t('loyalty.color')}>
          {THEMES.map((theme) => (
            <button key={theme} type="button" className={`swatch lc-theme-${theme} ${form.theme === theme ? 'active' : ''}`}
              aria-pressed={form.theme === theme} aria-label={t(`loyalty.theme_${theme}`)} onClick={() => set({ theme })} />
          ))}
        </div>

        <div className="grid-2">
          <label className="field">{t('loyalty.name_ru')}
            <input value={form.name_ru} required maxLength={60} placeholder={t('loyalty.name_example')}
              onChange={(e) => set({ name_ru: e.target.value })} />
          </label>
          <label className="field">{t('loyalty.name_tj')}
            <input value={form.name_tj} maxLength={60} placeholder={form.name_ru} onChange={(e) => set({ name_tj: e.target.value })} />
          </label>
        </div>

        <div className="field">
          {t('loyalty.stamps_needed')}
          <div className="stepper">
            <button type="button" className="step" aria-label={t('menu.less')}
              onClick={() => set({ stamps_needed: Math.max(2, form.stamps_needed - 1) })}>−</button>
            <span className="num step-value big-step">{form.stamps_needed}</span>
            <button type="button" className="step" aria-label={t('menu.more')}
              onClick={() => set({ stamps_needed: Math.min(30, form.stamps_needed + 1) })}>+</button>
            <span className="muted small">{t('loyalty.stamps_hint', { n: form.stamps_needed + 1 })}</span>
          </div>
        </div>

        <div className="grid-2">
          <label className="field">{t('loyalty.reward_ru')}
            <input value={form.reward_ru} required maxLength={80} placeholder={t('loyalty.reward_example')}
              onChange={(e) => set({ reward_ru: e.target.value })} />
          </label>
          <label className="field">{t('loyalty.reward_tj')}
            <input value={form.reward_tj} maxLength={80} placeholder={form.reward_ru} onChange={(e) => set({ reward_tj: e.target.value })} />
          </label>
        </div>
        <label className="field">{t('loyalty.reward_dish')}
          <select value={form.reward_dish_id} onChange={(e) => set({ reward_dish_id: e.target.value })}>
            <option value="">{t('loyalty.reward_dish_none')}</option>
            {(dishes ?? []).map((d) => <option key={d.id} value={d.id}>{localName(d)}</option>)}
          </select>
          <span className="hint">{t('loyalty.reward_dish_hint')}</span>
        </label>

        <fieldset className="dish-picker">
          <legend>{t('loyalty.dishes')} · <strong>{form.dish_ids.size}</strong></legend>
          <p className="hint">{t('loyalty.dishes_hint')}</p>
          {!dishes && <p className="muted">{t('common.loading')}</p>}
          {dishes && (
            <>
              <div className="chips scroll-chips">
                {['all', ...used].map((s) => (
                  <button key={s} type="button" className={`chip ${section === s ? 'active' : ''}`} aria-pressed={section === s}
                    onClick={() => setSection(s)}>{s === 'all' ? t('money.all') : t(`sections.${s}`)}</button>
                ))}
              </div>
              <div className="pick-grid">
                {visible.map((d) => {
                  const on = form.dish_ids.has(d.id)
                  return (
                    <button key={d.id} type="button" className={`pick ${on ? 'on' : ''}`} aria-pressed={on} onClick={() => toggle(d.id)}>
                      <span className="pick-mark">{on ? <Icon name="check" size={16} strokeWidth={3} /> : <Icon name="plus" size={16} />}</span>
                      <span className="grow ellipsis">{localName(d)}</span>
                    </button>
                  )
                })}
              </div>
            </>
          )}
        </fieldset>

        {program && (
          <label className="check">
            <input type="checkbox" checked={form.is_active} onChange={(e) => set({ is_active: e.target.checked })} />
            <span>{t('loyalty.active')}<span className="hint block">{t('loyalty.active_hint')}</span></span>
          </label>
        )}

        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className="primary" disabled={busy}>{t('common.save')}</button>
        </div>
      </form>
    </Sheet>
  )
}

// ---------- QR для стойки ----------
export function PosterSheet({ program, tenantName, onClose }) {
  const { t, lang } = useI18n()
  const url = joinUrl(program.join_token)
  const pick = (ru, tj) => (lang === 'tj' ? tj : ru)
  return (
    <Sheet title={t('loyalty.poster')} onClose={onClose}>
      <div className="stack">
        <div className={`poster lc-theme-${program.theme}`} id="poster">
          <div className="poster-tenant">{tenantName}</div>
          <div className="poster-title">{pick(program.name_ru, program.name_tj)}</div>
          <div className="poster-sub">{t('loyalty.how_text', { n: program.stamps_needed, reward: pick(program.reward_ru, program.reward_tj) })}</div>
          <QrSvg value={url} className="poster-qr" />
          <div className="poster-call">{t('loyalty.poster_call')}</div>
        </div>
        <p className="hint center-text">{url}</p>
        <div className="grid-2">
          <button type="button" onClick={() => copyText(url)}>{t('loyalty.copy_link')}</button>
          <button type="button" className="primary" onClick={() => window.print()}>{t('loyalty.print')}</button>
        </div>
      </div>
    </Sheet>
  )
}

// ---------- Новая карта гостя (у кассы или в разделе) ----------
export function NewCardSheet({ programs, onClose, onCreated }) {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const active = programs.filter((p) => p.is_active)
  const [programId, setProgramId] = useState(active[0]?.id ?? '')
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [created, setCreated] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const save = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const card = await api.post('/loyalty/cards', { program_id: Number(programId), name, phone })
      setCreated(card)
      onCreated?.(card)
    } catch (err) {
      setError(err)
    }
    setBusy(false)
  }

  if (!active.length) {
    return <Sheet title={t('loyalty.new_card')} onClose={onClose}><p className="muted">{t('loyalty.no_programs')}</p></Sheet>
  }

  return (
    <Sheet title={t(created ? 'loyalty.card_ready' : 'loyalty.new_card')} onClose={onClose}>
      {created ? (
        <div className="stack">
          <p className="center-text">{t('loyalty.scan_to_get', { name: created.name })}</p>
          <QrSvg value={cardUrl(created.token)} className="big-qr" />
          <p className="center-text">{t('loyalty.code_is')} <strong className="num">{created.code}</strong></p>
          <div className="grid-2">
            <button type="button" onClick={() => copyText(cardUrl(created.token))}>{t('loyalty.copy_link')}</button>
            <button type="button" className="primary" onClick={onClose}>{t('loyalty.done')}</button>
          </div>
        </div>
      ) : (
        <form className="stack" onSubmit={save}>
          {active.length > 1 && (
            <div className="chips">
              {active.map((p) => (
                <button key={p.id} type="button" className={`chip ${programId === p.id ? 'active' : ''}`} aria-pressed={programId === p.id}
                  onClick={() => setProgramId(p.id)}>{localName(p)}</button>
              ))}
            </div>
          )}
          <label className="field">{t('suppliers.name')}
            <input value={name} required autoFocus maxLength={60} onChange={(e) => setName(e.target.value)} />
          </label>
          <label className="field">{t('suppliers.phone')}
            <input type="tel" value={phone} maxLength={30} placeholder={t('sale.optional')} onChange={(e) => setPhone(e.target.value)} />
          </label>
          {error && <p className="alert" role="alert">{errorText(error)}</p>}
          <div className="grid-2">
            <button type="button" onClick={onClose}>{t('common.cancel')}</button>
            <button className="primary" disabled={busy || !name.trim()}>{t('loyalty.give_card')}</button>
          </div>
        </form>
      )}
    </Sheet>
  )
}

// ---------- Карта гостя ----------
export function CardSheet({ cardId, tenantName, onClose, onChanged }) {
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { can } = useAuth()
  const manage = can('loyalty')
  const [card, setCard] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const load = () => api.get(`/loyalty/cards/${cardId}`).then(setCard).catch(setError)
  useEffect(() => {
    load()
  }, [cardId]) // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (request, message) => {
    setBusy(true)
    setError(null)
    try {
      await request()
      toast(message)
      await load()
      onChanged?.()
    } catch (err) {
      setError(err)
    }
    setBusy(false)
  }

  if (!card) {
    return <Sheet title={t('loyalty.card')} onClose={onClose}>{error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>}</Sheet>
  }

  const programName = lang === 'tj' ? card.program_name_tj : card.program_name_ru
  return (
    <Sheet title={card.name} onClose={onClose}>
      <div className="stack">
        <LoyaltyCard3D tenantName={tenantName} programName={programName} needed={card.stamps_needed} stamps={card.stamps}
          guestName={card.name} code={card.code} qrValue={cardUrl(card.token)} theme={card.theme} />
        <p className="hint center-text">{t('loyalty.tap_to_flip_staff')}</p>

        <div className="stat-row">
          <div><span className="num">{num(card.stamps)}/{card.stamps_needed}</span><span>{t('loyalty.now')}</span></div>
          <div><span className="num">{num(card.total_stamps)}</span><span>{t('loyalty.total')}</span></div>
          <div><span className="num">{card.rewards}</span><span>{t('loyalty.rewards')}</span></div>
        </div>

        {card.rewards_ready > 0 && (
          <button type="button" className="primary big gift-button" disabled={busy}
            onClick={() => act(() => api.post(`/loyalty/cards/${card.id}/redeem`), t('loyalty.redeemed'))}>
            🎁 {t('loyalty.redeem')}
          </button>
        )}
        {manage && (
          <div className="grid-2">
            <button type="button" disabled={busy || card.stamps < 1}
              onClick={() => act(() => api.post(`/loyalty/cards/${card.id}/stamps`, { count: -1 }), t('loyalty.stamp_removed'))}>
              − {t('loyalty.stamp')}
            </button>
            <button type="button" disabled={busy}
              onClick={() => act(() => api.post(`/loyalty/cards/${card.id}/stamps`, { count: 1 }), t('loyalty.stamp_added'))}>
              + {t('loyalty.stamp')}
            </button>
          </div>
        )}
        <div className="grid-2">
          <button type="button" onClick={async () => toast(t(await copyText(cardUrl(card.token)) ? 'loyalty.copied' : 'errors.error'))}>
            {t('loyalty.copy_link')}
          </button>
          {card.phone ? <a className="button-link" href={`tel:${card.phone.replace(/[^\d+]/g, '')}`}>{card.phone}</a> : <span />}
        </div>

        {error && <p className="alert" role="alert">{errorText(error)}</p>}

        <div className="card list">
          {card.events.map((e, i) => (
            <div key={i} className="list-row static">
              <span className={`ev-dot ev-${e.kind}`} />
              <div className="grow">
                <strong>{t(`loyalty.ev_${e.kind}`, { n: num(e.stamps) })}</strong>
                <div className="muted small">{formatDateTime(e.created_at)}{e.author_name && ` · ${e.author_name}`}</div>
              </div>
            </div>
          ))}
        </div>

        {manage && (
          <button type="button" className={card.is_active ? 'danger' : ''} disabled={busy}
            onClick={() => act(() => api.patch(`/loyalty/cards/${card.id}`, { is_active: !card.is_active }),
              t(card.is_active ? 'loyalty.hidden' : 'common.saved'))}>
            {t(card.is_active ? 'loyalty.hide_card' : 'loyalty.show_card')}
          </button>
        )}
      </div>
    </Sheet>
  )
}

// ---------- Сканер QR (камера телефона) ----------
export const canScan = () => 'BarcodeDetector' in window && window.isSecureContext && !!navigator.mediaDevices

export function QrScanner({ onResult, onClose }) {
  const { t } = useI18n()
  const video = useRef(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    let stream
    let stopped = false
    const detector = new window.BarcodeDetector({ formats: ['qr_code'] })
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' } }).then((s) => {
      stream = s
      video.current.srcObject = s
      video.current.play()
      const tick = async () => {
        if (stopped) return
        try {
          const codes = await detector.detect(video.current)
          if (codes.length) {
            onResult(codes[0].rawValue)
            return
          }
        } catch { /* кадр ещё не готов */ }
        setTimeout(tick, 250)
      }
      tick()
    }).catch(() => setError(t('loyalty.no_camera')))
    return () => {
      stopped = true
      stream?.getTracks().forEach((track) => track.stop())
    }
  }, [onResult, t])

  return (
    <Sheet title={t('loyalty.scan')} onClose={onClose}>
      {error ? <p className="alert">{error}</p> : <video ref={video} className="scanner" playsInline muted />}
    </Sheet>
  )
}
