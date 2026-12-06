// Смена кассира. Открыть: «Сколько денег в кассе сейчас?» (например, 3000).
// Закрыть: было в начале + пришло наличными − ушло = должно быть; пересчитали → недостача / излишек.
// Внизу — прошлые смены. Считается только эта смена, прошлые деньги не тянутся.
import { useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDateTime, formatDirams, parseMoney } from '../services/format'
import Money from './Money'
import Sheet from './Sheet'

export default function ShiftSheet({ current, onClose, onDone }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const opening = !current.open
  const blind = !current.full // кассир: пересчитал и вписал, «должно быть» и недостачу видит владелец
  const [history, setHistory] = useState([])
  const [amount, setAmount] = useState('')
  const [write, setWrite] = useState(true)
  const [comment, setComment] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => { api.get('/shifts').then(setHistory).catch(() => {}) }, [])

  const dirams = parseMoney(amount)
  const diff = opening || blind || dirams == null ? null : dirams - current.expected

  const save = async (e) => {
    e.preventDefault()
    if (dirams == null) return
    setBusy(true)
    try {
      const result = opening
        ? await api.post('/shifts/open', { opening: dirams, comment })
        : await api.post('/shifts/close', { counted: dirams, comment, write_difference: write && diff !== 0 })
      onDone(opening ? 'open' : 'close', result)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t(opening ? 'shift.open_title' : 'shift.title')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        {opening ? (
          <label className="field">{t('shift.opening_ask')}
            <input inputMode="decimal" value={amount} autoFocus placeholder="0,00" onChange={(e) => setAmount(e.target.value)} />
            <span className="hint">{t('shift.opening_hint')}</span>
          </label>
        ) : (
          <>
            <p className="muted small">{t('shift.opened_info', { name: current.opened_by_name ?? '—', time: formatDateTime(current.opened_at) })}</p>
            {blind && <p className="hint">{t('shift.blind_hint')}</p>}
            {!blind && <>
            <div className="card shift-calc">
              <div className="row-between"><span>{t('shift.opening')}</span><Money dirams={current.opening} /></div>
              <div className="row-between"><span>+ {t('shift.cash_in')}</span><Money dirams={current.cash_in} tone="income" /></div>
              <div className="row-between"><span>− {t('shift.cash_out')}</span><Money dirams={current.cash_out} tone="expense" /></div>
              <div className="row-between shift-expected"><strong>= {t('shift.expected')}</strong><Money dirams={current.expected} /></div>
            </div>
            <details className="card small shift-sales">
              <summary>{t('shift.sales', { n: current.sales_count })} · <Money dirams={current.revenue} /></summary>
              {current.by_method.map((m) => (
                <div key={m.method} className="row-between muted"><span>{t(`methods.${m.method}`)}</span><Money dirams={m.amount} /></div>
              ))}
            </details>
            </>}
            <label className="field">{t('shift.counted')}
              <input inputMode="decimal" value={amount} autoFocus placeholder="0,00" onChange={(e) => setAmount(e.target.value)} />
            </label>
            {diff != null && (
              <p className={`note ${diff === 0 ? 'good' : diff < 0 ? 'shortage' : 'surplus'}`} role="status">
                {diff === 0 ? t('shift.ok') : t(diff < 0 ? 'shift.short' : 'shift.over', { sum: formatDirams(Math.abs(diff)) })}
              </p>
            )}
            {diff != null && diff !== 0 && (
              <label className="check">
                <input type="checkbox" checked={write} onChange={(e) => setWrite(e.target.checked)} />
                <span>{t('shift.write')}<span className="hint block">{t(diff < 0 ? 'shift.write_short' : 'shift.write_over')}</span></span>
              </label>
            )}
          </>
        )}
        <label className="field">{t('money.comment')}
          <input value={comment} maxLength={200} placeholder={t(opening ? 'shift.open_comment_example' : 'shift.comment_example')} onChange={(e) => setComment(e.target.value)} />
        </label>
        {error && <p className="alert">{errorText(error)}</p>}
        <button className="primary big" disabled={busy || dirams == null}>{t(opening ? 'shift.open' : 'shift.close')}</button>

        {history.length > 0 && (
          <div className="card list">
            <h2 className="list-title">{t('shift.history')}</h2>
            {history.slice(0, 7).map((s) => (
              <div key={s.id} className="list-row static">
                <div className="grow">
                  <strong>{formatDateTime(s.closed_at ?? s.opened_at)}{s.closed_by_name && ` · ${s.closed_by_name}`}</strong>
                  {s.opening != null && (
                    <div className="muted small">{t('shift.hist_line', { opening: formatDirams(s.opening), expected: formatDirams(s.expected ?? 0), counted: formatDirams(s.counted ?? 0) })}</div>
                  )}
                  {s.comment && <div className="small shift-comment">«{s.comment}»</div>}
                </div>
                {s.difference != null && (
                  <span className={`num small ${s.difference < 0 ? 'tone-expense' : s.difference > 0 ? 'tone-income' : ''}`}>
                    {s.difference === 0 ? '✓' : `${s.difference > 0 ? '+' : '−'}${formatDirams(Math.abs(s.difference))}`}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </form>
    </Sheet>
  )
}
