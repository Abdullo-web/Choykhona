// Счёт стола: блюда с − / +, заказ гостя по QR («Принять»), «Добавить блюда», «Закрыть счёт» (оплата как на кассе).
import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useDanger } from '../hooks/useDanger'
import { api } from '../services/api'
import { formatDirams, formatPrice } from '../services/format'
import DishPicker from './DishPicker'
import ReceiptSheet from './ReceiptSheet'
import Sheet from './Sheet'

export const sinceText = (t, iso) => {
  const min = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  return min < 60 ? t('tables.min', { n: min }) : t('tables.hours', { h: Math.floor(min / 60), m: min % 60 })
}

export default function OrderSheet({ orderId, onClose, onChanged, onClosed }) {
  const confirmDanger = useDanger()
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const [order, setOrder] = useState(null)
  const [picking, setPicking] = useState(false)
  const [paying, setPaying] = useState(false)
  const [error, setError] = useState(null)

  const load = useCallback(() => api.get(`/orders/${orderId}`).then(setOrder).catch(setError), [orderId])
  useEffect(() => {
    load()
    const timer = setInterval(load, 10000) // заказ гостя по QR появится сам
    return () => clearInterval(timer)
  }, [load])

  const act = async (request) => {
    setError(null)
    try {
      setOrder(await request())
      onChanged?.()
    } catch (err) {
      setError(err)
    }
  }

  if (!order) {
    return <Sheet title={t('tables.order')} onClose={onClose}>{error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>}</Sheet>
  }

  const name = (i) => `${lang === 'tj' ? i.name_tj : i.name_ru}${i.half ? ' ½' : ''}`
  const accepted = order.items.filter((i) => i.status === 'accepted')
  const pending = order.items.filter((i) => i.status === 'pending')
  const canCancel = accepted.length === 0 || can('money.delete')
  // для окна оплаты: строки как на кассе (только для показа)
  const receiptLines = accepted.map((i) => ({ key: String(i.id), dish: { id: i.dish_id, name_ru: i.name_ru, name_tj: i.name_tj }, half: i.half, qty: i.qty, price: i.unit_price }))

  return (
    <Sheet title={order.table_name} onClose={onClose}>
      <div className="stack">
        <p className="muted small">
          {t('tables.opened', { time: sinceText(t, order.created_at) })}
          {order.guests_count && ` · ${t('tables.guests', { n: order.guests_count })}`}
          {order.opened_by_name ? ` · ${order.opened_by_name}` : ` · ${t('tables.by_qr')}`}
        </p>

        {pending.length > 0 && (
          <div className="card stack-tight guest-order">
            <strong>{t('tables.guest_order')}</strong>
            {pending.map((i) => (
              <div key={i.id} className="row-between">
                <span>{name(i)} ×{i.qty}{i.note && <span className="muted small"> · {i.note}</span>}</span>
                <button type="button" className="icon-button" aria-label={t('common.delete')}
                  onClick={() => act(() => api.patch(`/orders/${order.id}/items/${i.id}`, { qty: 0 }))}>×</button>
              </div>
            ))}
            <button type="button" className="primary" onClick={() => act(() => api.post(`/orders/${order.id}/accept`))}>{t('tables.accept')}</button>
          </div>
        )}

        <div className="receipt-lines">
          {accepted.length === 0 && <p className="muted center-text">{t('tables.empty')}</p>}
          {accepted.map((i) => (
            <div key={i.id} className="receipt-line">
              <div className="grow">
                <strong>{name(i)}</strong>
                <div className="muted small">{formatPrice(i.unit_price)} {t('common.som')}{i.source === 'guest' && ` · ${t('tables.by_qr')}`}</div>
              </div>
              <button type="button" className="step" aria-label={t('menu.less')}
                onClick={() => act(() => api.patch(`/orders/${order.id}/items/${i.id}`, { qty: i.qty - 1 }))}>−</button>
              <span className="num step-value">{i.qty}</span>
              <button type="button" className="step" aria-label={t('menu.more')}
                onClick={() => act(() => api.patch(`/orders/${order.id}/items/${i.id}`, { qty: i.qty + 1 }))}>+</button>
            </div>
          ))}
          <div className="row-between receipt-total">
            <strong>{t('sale.total')}</strong>
            <span className="num">{formatDirams(order.total)} {t('common.som')}</span>
          </div>
        </div>

        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <button type="button" className="dashed" onClick={() => setPicking(true)}>+ {t('tables.add_dishes')}</button>
        <div className="grid-2">
          <button type="button" className={canCancel ? 'danger' : ''} disabled={!canCancel}
            onClick={() => confirmDanger({ title: t('tables.cancel_confirm'), confirm: t('tables.cancel'), run: (h) => api.post(`/orders/${order.id}/cancel`, {}, h) }).then((ok) => ok && onClosed(null))}>
            {t('tables.cancel')}
          </button>
          <button type="button" className="primary big" disabled={!accepted.length} onClick={() => setPaying(true)}>{t('tables.close')}</button>
        </div>
      </div>

      {picking && (
        <DishPicker title={t('tables.add_to', { name: order.table_name })} onClose={() => setPicking(false)}
          onAdd={async (lines) => { await act(() => api.post(`/orders/${order.id}/items`, { lines })); setPicking(false) }} />
      )}
      {paying && (
        <ReceiptSheet readOnly title={`${t('tables.close')} · ${order.table_name}`} lines={receiptLines} onClose={() => setPaying(false)}
          submit={(payment) => api.post(`/orders/${order.id}/close`, payment)}
          onSold={(result) => { setPaying(false); onClosed(result) }} />
      )}
    </Sheet>
  )
}
