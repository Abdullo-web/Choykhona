// Чек: что продали, как заплатили, что списалось со склада, «Удалить продажу».
import { useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useDanger } from '../hooks/useDanger'
import { usePrint } from '../hooks/usePrint'
import { api } from '../services/api'
import { formatDateTime, formatDirams, formatQty } from '../services/format'
import Money from './Money'
import Sheet from './Sheet'

export function saleKindLabel(t, sale) {
  if (sale.kind === 'staff') return t('sale.staff_lunch')
  if (sale.kind === 'credit') return `${t('sale.credit')} · ${sale.guest_name}`
  return t(`methods.${sale.method}`)
}

export default function SaleDetailSheet({ saleId, onClose, onDeleted }) {
  const { t, localName, lang } = useI18n()
  const confirmDanger = useDanger()
  const errorText = useErrorText()
  const { printSale } = usePrint()
  const [sale, setSale] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.get(`/sales/${saleId}`).then(setSale).catch(setError)
  }, [saleId])

  const remove = async () => {
    const ok = await confirmDanger({ title: t('sale.delete_confirm'), run: (h) => api.del(`/sales/${saleId}`, h) })
    if (ok) onDeleted()
  }

  return (
    <Sheet title={sale ? t('sale.receipt_at', { time: formatDateTime(sale.created_at).slice(11) }) : t('common.loading')} onClose={onClose}>
      {error && <p className="alert">{errorText(error)}</p>}
      {sale && (
        <div className="stack">
          <p className="muted small">
            {saleKindLabel(t, sale)} · {sale.author_name}
            {sale.comment && ` · ${sale.comment}`}
            {sale.guests_count && ` · ${t('sale.guests_n', { n: sale.guests_count })}`}
          </p>
          <div className="receipt-lines">
            {sale.lines.map((l, i) => (
              <div key={i} className="row-between">
                <span>{lang === 'tj' ? l.name_tj : l.name_ru}{l.half && ' ½'} × {l.qty}</span>
                <Money dirams={l.line_total} currency={false} />
              </div>
            ))}
            {sale.discount > 0 && (
              <div className="row-between discount-line">
                <span>{t('sale.discount')}{sale.discount_reason && ` · ${sale.discount_reason}`}</span>
                <span className="num">−{formatDirams(sale.discount)}</span>
              </div>
            )}
            <div className="row-between receipt-total">
              <strong>{t('sale.total')}</strong>
              <Money dirams={sale.kind === 'staff' ? 0 : sale.total} />
            </div>
            {sale.cost != null && (
              <div className="row-between muted small"><span>{t('sale.cost')}</span><Money dirams={sale.cost} currency={false} /></div>
            )}
          </div>
          <div className="card-grid single">
            <strong>{t('sale.written_off')}</strong>
            {sale.written_off.length === 0 && <span className="muted small">{t('sale.nothing_written')}</span>}
            {sale.written_off.map((w) => (
              <div key={w.product_id} className="row-between small">
                <span>{localName(w)}</span>
                <span className="num">{formatQty(w.qty)} {t(`units.${w.unit}`)}</span>
              </div>
            ))}
          </div>
          <button type="button" onClick={() => printSale(sale)}>🖨 {t('print.button')}</button>
          {sale.can_delete && (
            <>
              <button type="button" className="danger" onClick={remove}>{t('sale.delete')}</button>
              <p className="hint center-text">{t('sale.delete_hint')}</p>
            </>
          )}
        </div>
      )}
    </Sheet>
  )
}
