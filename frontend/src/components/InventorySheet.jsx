// «Инвентаризация»: у каждого товара — сколько по программе и поле «насчитали». Заполняете только то,
// что пересчитали. Разница сама спишется (недостача) или придёт (излишек).
import { useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDateTime, formatQty } from '../services/format'
import Icon from './Icon'
import Money from './Money'
import Sheet from './Sheet'

const parse = (text) => {
  const clean = String(text).replace(/[\s ]/g, '').replace(',', '.')
  return /^\d+(\.\d{1,3})?$/.test(clean) ? clean : null
}

export default function InventorySheet({ products, onClose, onDone }) {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const [counts, setCounts] = useState({})
  const [search, setSearch] = useState('')
  const [comment, setComment] = useState('')
  const [history, setHistory] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get('/stock/inventories').then(setHistory).catch(() => {})
  }, [])

  const active = products.filter((p) => p.is_active)
  const shown = active.filter((p) => !search || localName(p).toLowerCase().includes(search.toLowerCase()))
  const filled = active.filter((p) => parse(counts[p.id] ?? '') != null)

  const save = async () => {
    setBusy(true)
    setError(null)
    try {
      const result = await api.post('/stock/inventories', { comment, lines: filled.map((p) => ({ product_id: p.id, counted: parse(counts[p.id]) })) })
      onDone(result)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t('inventory.title')} onClose={onClose}>
      <div className="stack">
        <p className="hint">{t('inventory.hint')}</p>
        <label className="search">
          <Icon name="search" size={18} />
          <input type="search" value={search} placeholder={t('stock.search')} onChange={(e) => setSearch(e.target.value)} />
        </label>
        <div className="card list">
          {shown.map((p) => {
            const value = parse(counts[p.id] ?? '')
            const diff = value == null ? null : Math.round((Number(value) - p.remaining) * 1000) / 1000
            return (
              <div key={p.id} className="list-row static inv-row">
                <div className="grow">
                  <strong>{localName(p)}</strong>
                  <div className="muted small">{t('inventory.by_program', { qty: formatQty(p.remaining), unit: t(`units.${p.unit}`) })}
                    {diff != null && diff !== 0 && (
                      <strong className={diff < 0 ? 'tone-expense' : 'tone-income'}> · {diff > 0 ? '+' : '−'}{formatQty(Math.abs(diff))}</strong>
                    )}
                    {diff === 0 && <strong className="tone-income"> · ✓</strong>}
                  </div>
                </div>
                <input className="inv-input" inputMode="decimal" value={counts[p.id] ?? ''} placeholder={formatQty(p.remaining)}
                  aria-label={`${t('inventory.counted')}: ${localName(p)}`} onChange={(e) => setCounts({ ...counts, [p.id]: e.target.value })} />
              </div>
            )
          })}
        </div>
        <label className="field">{t('money.comment')}
          <input value={comment} maxLength={200} placeholder={t('inventory.comment_example')} onChange={(e) => setComment(e.target.value)} />
        </label>
        {error && <p className="alert">{errorText(error)}</p>}
        <button type="button" className="primary big" disabled={busy || !filled.length} onClick={save}>
          {t('inventory.save', { n: filled.length })}
        </button>

        {history.length > 0 && (
          <div className="card list">
            <h2 className="list-title">{t('inventory.history')}</h2>
            {history.slice(0, 6).map((inv) => (
              <div key={inv.id} className="list-row static">
                <div className="grow"><strong>{formatDateTime(inv.created_at)}</strong>
                  <div className="muted small">{inv.author_name} · {t('inventory.changed', { n: inv.changed, all: inv.lines.length })}{inv.comment && ` · ${inv.comment}`}</div></div>
                {inv.loss_value ? <Money dirams={-inv.loss_value} tone="expense" currency={false} /> : null}
              </div>
            ))}
          </div>
        )}
      </div>
    </Sheet>
  )
}
