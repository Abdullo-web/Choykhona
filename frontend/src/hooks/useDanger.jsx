// Опасные действия (удалить чек, запись денег, движение склада, казан, оплату, сотрудника, отменить счёт):
// окно «Причина» (+ PIN владельца, если он задан). confirmDanger({ title, text, run }) — run(headers) делает запрос.
import { createContext, useCallback, useContext, useState } from 'react'
import Sheet from '../components/Sheet'
import { useAuth } from './useAuth'
import { useErrorText, useI18n } from './useI18n'

const DangerContext = createContext(null)
const QUICK = ['mistake', 'duplicate', 'guest_refused', 'test']

function DangerSheet({ ask, onDone }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { me } = useAuth()
  const needPin = Boolean(me?.tenant?.has_owner_pin)
  const [reason, setReason] = useState('')
  const [pin, setPin] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const ready = reason.trim().length >= 3 && (!needPin || pin.length >= 4)

  const submit = async (e) => {
    e.preventDefault()
    if (!ready || busy) return
    setBusy(true)
    setError(null)
    try {
      const headers = { 'X-Reason': encodeURIComponent(reason.trim()) }
      if (needPin) headers['X-Owner-Pin'] = pin
      const result = await ask.run(headers)
      onDone(result ?? true)
    } catch (err) {
      setError(err)
      if (err.code === 'owner_pin_wrong') setPin('')
      setBusy(false)
    }
  }

  return (
    <Sheet title={ask.title} onClose={() => onDone(null)}>
      <form className="stack" onSubmit={submit}>
        {ask.text && <p className="muted">{ask.text}</p>}
        <label className="field">{t('danger.reason')}
          <input value={reason} maxLength={200} autoFocus placeholder={t('danger.reason_placeholder')} onChange={(e) => setReason(e.target.value)} />
        </label>
        <div className="chips">
          {QUICK.map((k) => (
            <button key={k} type="button" className={`chip ${reason === t(`danger.q_${k}`) ? 'active' : ''}`} onClick={() => setReason(t(`danger.q_${k}`))}>
              {t(`danger.q_${k}`)}
            </button>
          ))}
        </div>
        {needPin && (
          <label className="field">{t('danger.pin')}
            <input className="pin-input" type="password" inputMode="numeric" autoComplete="off" maxLength={6} value={pin}
              placeholder="••••" onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))} />
            <span className="hint">{t('danger.pin_hint')}</span>
          </label>
        )}
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={() => onDone(null)}>{t('common.cancel')}</button>
          <button className="expense-button" disabled={!ready || busy}>{ask.confirm ?? t('danger.confirm')}</button>
        </div>
      </form>
    </Sheet>
  )
}

export function DangerProvider({ children }) {
  const [ask, setAsk] = useState(null)
  const confirmDanger = useCallback((options) => new Promise((resolve) => setAsk({ ...options, resolve })), [])
  const done = (result) => { ask?.resolve(result); setAsk(null) }
  return (
    <DangerContext.Provider value={confirmDanger}>
      {children}
      {ask && <DangerSheet ask={ask} onDone={done} />}
    </DangerContext.Provider>
  )
}

export const useDanger = () => useContext(DangerContext)
