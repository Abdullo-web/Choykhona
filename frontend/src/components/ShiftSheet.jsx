// «Закрыть смену»: сколько должно быть наличных, сколько насчитали, разница (недостача / излишек),
// записать разницу в «Деньги». Внизу — прошлые закрытия.
import { useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDateTime, formatDirams, parseMoney } from '../services/format'
import Money from './Money'
import Sheet from './Sheet'

export default function ShiftSheet({ onClose, onDone }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [preview, setPreview] = useState(null)
  const [history, setHistory] = useState([])
  const [counted, setCounted] = useState('')
  const [write, setWrite] = useState(true)
  const [comment, setComment] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get('/shifts/preview').then(setPreview).catch(setError)
    api.get('/shifts').then(setHistory).catch(() => {})
  }, [])

  const dirams = parseMoney(counted)
  const diff = dirams == null || !preview ? null : dirams - preview.expected_cash

  const save = async (e) => {
    e.preventDefault()
    if (dirams == null) return
    setBusy(true)
    try {
      const result = await api.post('/shifts', { counted: dirams, comment, write_difference: write && diff !== 0 })
      onDone(result)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t('shift.title')} onClose={onClose}>
      {!preview ? (error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>) : (
        <form className="stack" onSubmit={save}>
          <div className="card stat ink-card">
            <span className="muted small">{t('shift.expected')}</span>
            <span className="num shift-big">{formatDirams(preview.expected_cash)} {t('common.som')}</span>
          </div>
          <div className="card stack-tight small">
            <div className="row-between"><span>{t('shift.sales', { n: preview.sales_count })}</span><Money dirams={preview.revenue} /></div>
            {preview.by_method.map((m) => (
              <div key={m.method} className="row-between muted"><span>{t(`methods.${m.method}`)}</span><Money dirams={m.amount} /></div>
            ))}
            <div className="row-between"><span>{t('shift.cash_in')}</span><Money dirams={preview.cash_in} tone="income" /></div>
            <div className="row-between"><span>{t('shift.cash_out')}</span><Money dirams={preview.cash_out} tone="expense" /></div>
          </div>
          <label className="field">{t('shift.counted')}
            <input inputMode="decimal" value={counted} autoFocus placeholder="0,00" onChange={(e) => setCounted(e.target.value)} />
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
          <label className="field">{t('money.comment')}
            <input value={comment} maxLength={200} onChange={(e) => setComment(e.target.value)} />
          </label>
          {error && <p className="alert">{errorText(error)}</p>}
          <button className="primary big" disabled={busy || dirams == null}>{t('shift.close')}</button>

          {history.length > 0 && (
            <div className="card list">
              <h2 className="list-title">{t('shift.history')}</h2>
              {history.slice(0, 7).map((s) => (
                <div key={s.id} className="list-row static">
                  <div className="grow"><strong>{formatDateTime(s.created_at)}</strong><div className="muted small">{s.author_name}{s.comment && ` · ${s.comment}`}</div></div>
                  <span className={`num small ${s.difference < 0 ? 'tone-expense' : s.difference > 0 ? 'tone-income' : ''}`}>
                    {s.difference === 0 ? '✓' : `${s.difference > 0 ? '+' : '−'}${formatDirams(Math.abs(s.difference))}`}
                  </span>
                </div>
              ))}
            </div>
          )}
        </form>
      )}
    </Sheet>
  )
}
