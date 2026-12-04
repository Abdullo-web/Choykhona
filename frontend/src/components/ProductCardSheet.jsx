// Карточка товара: остаток, цена и сумма (с правом «цены»), партии со сроками, история движений, «Изменить».
import { useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatQty } from '../services/format'
import Icon from './Icon'
import Money from './Money'
import Sheet from './Sheet'

export function MoveRow({ move, onClick, showProduct = true }) {
  const { t, lang } = useI18n()
  const unit = t(`units.${move.unit}`)
  const sign = move.type === 'in' ? '+' : '−'
  const title = showProduct ? (lang === 'tj' ? move.product_tj : move.product_ru) : t(`stock.type_${move.type}`)
  const details = [move.date.split('-').reverse().slice(0, 2).join('.'), move.author_name]
  if (move.supplier_name) details.push(move.supplier_name)
  if (move.comment) details.push(move.comment)
  const Row = onClick ? 'button' : 'div'
  return (
    <Row type={onClick ? 'button' : undefined} className={`list-row ${onClick ? '' : 'static'}`} onClick={onClick}>
      <span className={`move-badge move-${move.type}`}>{{ in: '+', out: '−', writeoff: '×', sale: '−', cook: '−' }[move.type]}</span>
      <div className="grow">
        <strong>{title}</strong>
        <div className="muted small ellipsis">{details.join(' · ')}</div>
      </div>
      {move.has_photo && <span className="photo-mark" title={t('stock.photo')}><Icon name="camera" size={18} /></span>}
      <span className={`num move-qty move-${move.type}-text`}>{sign}{formatQty(move.qty)} {unit}</span>
    </Row>
  )
}

export default function ProductCardSheet({ productId, onClose, onEdit, onMove }) {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.get(`/stock/products/${productId}`).then(setData).catch(setError)
  }, [productId])

  const p = data?.product
  const unit = p ? t(`units.${p.unit}`) : ''

  return (
    <Sheet title={p ? localName(p) : t('common.loading')} onClose={onClose}>
      {error && <p className="alert">{errorText(error)}</p>}
      {p && (
        <div className="stack">
          <div className="card-grid">
            <div><span className="muted small">{t('stock.remaining')}</span>
              <div className={`num big-num ${p.low ? 'tone-expense' : ''}`}>{formatQty(p.remaining)} {unit}</div></div>
            {p.last_price !== null && (
              <div><span className="muted small">{t('stock.last_price')}</span>
                <div className="big-num"><Money dirams={p.last_price} currency={false} /></div></div>
            )}
            {p.value !== null && (
              <div><span className="muted small">{t('stock.value')}</span><div><Money dirams={p.value} /></div></div>
            )}
            <div><span className="muted small">{t('stock.min_and_shelf')}</span>
              <div>{formatQty(p.min_qty)} {unit} · {p.shelf_days ? t('stock.days', { n: p.shelf_days }) : '—'}</div></div>
          </div>

          {data.batches.length > 0 && p.shelf_days && (
            <div className="card stack-tight">
              <h2>{t('stock.batches')}</h2>
              {data.batches.map((b) => (
                <div key={b.date} className="row-between">
                  <span>{t('stock.batch_from', { date: b.date.split('-').reverse().slice(0, 2).join('.') })} · {formatQty(b.qty_left)} {unit}</span>
                  <span className={`small strong ${b.days_left <= 1 ? 'tone-expense' : 'muted'}`}>
                    {b.days_left < 0 ? t('stock.expired_days', { n: -b.days_left })
                      : b.days_left === 0 ? t('stock.use_today')
                        : b.days_left === 1 ? t('stock.use_tomorrow') : t('stock.days_left', { n: b.days_left })}
                  </span>
                </div>
              ))}
              <p className="hint">{t('stock.fifo_hint')}</p>
            </div>
          )}

          {(can('stock.move') || can('products.edit')) && (
            <div className="grid-2">
              {can('stock.move') && p.is_active && <button type="button" className="outline-income" onClick={() => onMove(p.id)}>{t('stock.btn_in')}</button>}
              {can('products.edit') && <button type="button" onClick={() => onEdit(p)}>{t('stock.edit')}</button>}
            </div>
          )}

          <div className="card list">
            <h2 className="list-title">{t('stock.history')}</h2>
            {data.history.length === 0 && <p className="muted small list-empty">{t('stock.no_moves')}</p>}
            {data.history.map((m) => <MoveRow key={m.id} move={m} showProduct={false} />)}
          </div>
        </div>
      )}
    </Sheet>
  )
}
