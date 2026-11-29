// Карточка движения склада: подробности, фото чека, «Удалить» (право «Удалять движения склада»).
import { useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDateTime, formatQty } from '../services/format'
import Money from './Money'
import Sheet from './Sheet'

export default function MoveSheet({ move, onClose, onDeleted }) {
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const unit = t(`units.${move.unit}`)

  const remove = async () => {
    const question = move.paid ? t('stock.delete_move_paid_confirm') : t('stock.delete_move_confirm')
    if (!window.confirm(question)) return
    setBusy(true)
    try {
      await api.del(`/stock/moves/${move.id}`)
      onDeleted()
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t(`stock.type_${move.type}`)} onClose={onClose}>
      <div className="stack">
        <div className={`num amount-big move-${move.type}-text`}>
          {move.type === 'in' ? '+' : '−'}{formatQty(move.qty)} {unit}
        </div>
        <dl className="details">
          <dt>{t('stock.product')}</dt><dd>{lang === 'tj' ? move.product_tj : move.product_ru}</dd>
          {move.unit_price !== null && (<><dt>{t('stock.price')}</dt><dd><Money dirams={move.unit_price} /> / {unit}</dd></>)}
          {move.total !== null && (<><dt>{t('stock.total')}</dt><dd><Money dirams={move.total} /></dd></>)}
          {move.supplier_name && (<><dt>{t('stock.supplier')}</dt><dd>{move.supplier_name}</dd></>)}
          {move.type === 'in' && (
            <><dt>{t('stock.payment')}</dt><dd>
              {move.supplier_id && move.paid_now !== null && move.total !== null
                ? (move.paid_now >= move.total ? t('suppliers.paid_full')
                  : move.paid_now > 0 ? <>{t('suppliers.paid_part')} <Money dirams={move.paid_now} />, {t('stock.on_credit').toLowerCase()} <Money dirams={move.total - move.paid_now} /></>
                    : t('suppliers.on_credit'))
                : t(move.paid ? 'stock.paid_yes' : 'stock.paid_no')}
            </dd></>
          )}
          <dt>{t('money.date')}</dt><dd>{move.date.split('-').reverse().join('.')}</dd>
          <dt>{t('money.recorded')}</dt><dd>{formatDateTime(move.created_at)} · {move.author_name}</dd>
          {move.comment && (<><dt>{t(move.type === 'writeoff' ? 'stock.reason' : 'money.comment')}</dt><dd>{move.comment}</dd></>)}
        </dl>
        {move.has_photo && (
          <a href={`/api/stock/moves/${move.id}/photo`} target="_blank" rel="noreferrer">
            <img src={`/api/stock/moves/${move.id}/photo`} alt={t('stock.photo')} className="photo-full" />
          </a>
        )}
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        {move.can_delete && <button type="button" className="danger" onClick={remove} disabled={busy}>{t('stock.delete_move')}</button>}
      </div>
    </Sheet>
  )
}
