// Карточка поставщика: долг и «с какого числа», «Оплатить долг», история закупок и оплат,
// «Цены у этого поставщика», «Изменить» и «Скрыть».
import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useDanger } from '../hooks/useDanger'
import { api } from '../services/api'
import { formatDirams, isoDate, parseMoney } from '../services/format'
import Icon from './Icon'
import MethodPicker, { MethodBadge } from './MethodPicker'
import Money from './Money'
import Sheet from './Sheet'
import SupplierDebt from './SupplierDebt'

const shortDate = (iso) => iso.split('-').reverse().slice(0, 2).join('.')

export default function SupplierCardSheet({ supplierId, onClose, onEdit, onChanged }) {
  const confirmDanger = useDanger()
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [pay, setPay] = useState(null) // форма оплаты: { amount, method, date }
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    api.get(`/suppliers/${supplierId}`).then(setData).catch(setError)
  }, [supplierId])

  useEffect(() => {
    load()
  }, [load])

  const run = async (action, text) => {
    setBusy(true)
    setError(null)
    try {
      await action()
      setPay(null)
      load()
      onChanged(text)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const s = data?.supplier

  const submitPay = (e) => {
    e.preventDefault()
    const amount = parseMoney(pay.amount)
    if (!amount) return setError({ code: 'amount_invalid' })
    run(() => api.post(`/suppliers/${s.id}/payments`, {
      amount, method: pay.method, date: can('backdate') ? pay.date : null,
    }), 'suppliers.paid_done')
  }

  const deletePayment = (id) => {
    confirmDanger({ title: t('suppliers.delete_payment_confirm'), run: (h) => api.del(`/suppliers/payments/${id}`, h) })
      .then((ok) => ok && run(async () => {}, 'common.deleted'))
  }

  const toggleHidden = () =>
    run(() => api.patch(`/suppliers/${s.id}`, { is_active: !s.is_active }),
      s.is_active ? 'suppliers.hidden_done' : 'suppliers.shown_done')

  return (
    <Sheet title={s ? s.name : t('common.loading')} onClose={onClose}>
      {error && <p className="alert" role="alert">{errorText(error)}</p>}
      {s && (
        <div className="stack">
          <div className="card-grid single">
            <div className="row-between">
              <div>
                <SupplierDebt debt={s.debt} className="big-num strong" />
                {s.debt_since && <div className="muted small">{t('suppliers.since', { date: shortDate(s.debt_since) })}</div>}
              </div>
              {s.phone && (
                <a className="call-button" href={`tel:${s.phone.replace(/[^\d+]/g, '')}`} aria-label={t('suppliers.call')}>
                  <Icon name="phone" size={20} />
                </a>
              )}
            </div>
            {(s.phone || s.comment) && <div className="muted small">{[s.phone, s.comment].filter(Boolean).join(' · ')}</div>}
          </div>

          {!pay && s.debt > 0 && (
            <button type="button" className="primary big"
              onClick={() => setPay({ amount: formatDirams(s.debt).replace(/ /g, ' '), method: 'cash', date: isoDate(new Date()) })}>
              {t('suppliers.pay_debt')}
            </button>
          )}
          {pay && (
            <form className="card stack pay-form" onSubmit={submitPay}>
              <h2>{t('suppliers.pay_debt')}</h2>
              <div className={can('backdate') ? 'grid-2' : ''}>
                <label className="field">
                  {t('money.amount')}
                  <input className="num" inputMode="decimal" value={pay.amount} autoFocus
                    onChange={(e) => setPay({ ...pay, amount: e.target.value })} />
                </label>
                {can('backdate') && (
                  <label className="field">
                    {t('money.date')}
                    <input type="date" value={pay.date} max={isoDate(new Date())} onChange={(e) => setPay({ ...pay, date: e.target.value })} />
                  </label>
                )}
              </div>
              <MethodPicker value={pay.method} onChange={(m) => setPay({ ...pay, method: m })} label={t('money.how_paid_out')} />
              <p className="hint">{t('suppliers.pay_hint')}</p>
              <div className="grid-2">
                <button type="button" onClick={() => setPay(null)}>{t('common.cancel')}</button>
                <button className="primary" disabled={busy}>{t('suppliers.pay')}</button>
              </div>
            </form>
          )}

          <div className="card list">
            <h2 className="list-title">{t('suppliers.history')}</h2>
            {data.history.length === 0 && <p className="muted small list-empty">{t('suppliers.no_history')}</p>}
            {data.history.map((h) => (
              <div key={`${h.kind}-${h.id}`} className="list-row static">
                <div className="grow">
                  <strong>{h.kind === 'purchase' ? (lang === 'tj' ? h.title_tj : h.title) : t('suppliers.payment')}</strong>
                  <div className="muted small">
                    {shortDate(h.date)} · {h.author_name}
                    {h.kind === 'purchase' && (
                      h.paid_now >= h.amount ? ` · ${t('suppliers.paid_full')}`
                        : h.paid_now > 0 ? <> · {t('suppliers.paid_part')} <Money dirams={h.paid_now} currency={false} /></>
                          : ` · ${t('suppliers.on_credit')}`
                    )}
                  </div>
                </div>
                {h.method && <MethodBadge method={h.method} />}
                <Money dirams={h.kind === 'payment' ? -h.amount : h.amount} currency={false}
                  tone={h.kind === 'payment' ? 'income' : undefined} />
                {h.can_delete && (
                  <button type="button" className="icon-button" aria-label={t('suppliers.delete_payment')}
                    onClick={() => deletePayment(h.id)} disabled={busy}>
                    <Icon name="close" size={18} />
                  </button>
                )}
              </div>
            ))}
          </div>

          {data.prices.length > 0 && (
            <div className="card stack-tight">
              <h2>{t('suppliers.prices')}</h2>
              {data.prices.map((p) => (
                <div key={p.product_id} className="price-row">
                  <div className="row-between">
                    <strong>{lang === 'tj' ? p.name_tj : p.name_ru}, {t(`units.${p.unit}`)}</strong>
                    <Money dirams={p.points[0].unit_price} currency={false} />
                  </div>
                  <div className="muted small">
                    {p.points.slice(0, 5).map((pt) => `${shortDate(pt.date)} — ${formatDirams(pt.unit_price)}`).join(' · ')}
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="grid-2">
            <button type="button" onClick={() => onEdit(s)}>{t('stock.edit')}</button>
            <button type="button" onClick={toggleHidden} disabled={busy}>{t(s.is_active ? 'suppliers.hide' : 'suppliers.show')}</button>
          </div>
        </div>
      )}
    </Sheet>
  )
}
