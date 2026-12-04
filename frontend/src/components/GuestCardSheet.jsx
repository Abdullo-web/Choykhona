// Карточка гостя: долг и «с какого числа», «Принять оплату», история (что брал в долг и когда платил),
// «Изменить», «Скрыть».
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

const shortDate = (iso) => iso.split('-').reverse().slice(0, 2).join('.')

export function GuestDebt({ debt, className = '' }) {
  const { t } = useI18n()
  if (debt === 0) return <span className={`muted ${className}`}>{t('guests.no_debt')}</span>
  if (debt < 0) return <span className={`muted ${className}`}>{t('suppliers.overpaid')} <Money dirams={-debt} /></span>
  return <span className={`tone-income ${className}`}>{t('guests.owes')} <Money dirams={debt} /></span>
}

export default function GuestCardSheet({ guestId, onClose, onEdit, onChanged }) {
  const confirmDanger = useDanger()
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [pay, setPay] = useState(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    api.get(`/guests/${guestId}`).then(setData).catch(setError)
  }, [guestId])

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

  const g = data?.guest
  const submitPay = (e) => {
    e.preventDefault()
    const amount = parseMoney(pay.amount)
    if (!amount) return setError({ code: 'amount_invalid' })
    run(() => api.post(`/guests/${g.id}/payments`, { amount, method: pay.method, date: can('backdate') ? pay.date : null }),
      'guests.paid_done')
  }

  return (
    <Sheet title={g ? g.name : t('common.loading')} onClose={onClose}>
      {error && <p className="alert" role="alert">{errorText(error)}</p>}
      {g && (
        <div className="stack">
          <div className="card-grid single">
            <div className="row-between">
              <div>
                <GuestDebt debt={g.debt} className="big-num strong" />
                {g.debt_since && <div className="muted small">{t('guests.since', { date: shortDate(g.debt_since) })}</div>}
              </div>
              {g.phone && (
                <a className="call-button" href={`tel:${g.phone.replace(/[^\d+]/g, '')}`} aria-label={t('suppliers.call')}>
                  <Icon name="phone" size={20} />
                </a>
              )}
            </div>
            {g.phone && <div className="muted small">{g.phone}</div>}
          </div>

          {!pay && g.debt > 0 && (
            <button type="button" className="income-button big"
              onClick={() => setPay({ amount: formatDirams(g.debt).replace(/ /g, ' '), method: 'cash', date: isoDate(new Date()) })}>
              {t('guests.accept')}
            </button>
          )}
          {pay && (
            <form className="card stack pay-form" onSubmit={submitPay}>
              <h2>{t('guests.accept')}</h2>
              <div className={can('backdate') ? 'grid-2' : ''}>
                <label className="field">
                  {t('money.amount')}
                  <input className="num" inputMode="decimal" value={pay.amount} autoFocus onChange={(e) => setPay({ ...pay, amount: e.target.value })} />
                </label>
                {can('backdate') && (
                  <label className="field">
                    {t('money.date')}
                    <input type="date" value={pay.date} max={isoDate(new Date())} onChange={(e) => setPay({ ...pay, date: e.target.value })} />
                  </label>
                )}
              </div>
              <MethodPicker value={pay.method} onChange={(m) => setPay({ ...pay, method: m })} label={t('money.how_paid_in')} />
              <p className="hint">{t('guests.accept_hint')}</p>
              <div className="grid-2">
                <button type="button" onClick={() => setPay(null)}>{t('common.cancel')}</button>
                <button className="income-button" disabled={busy}>{t('guests.accept_short')}</button>
              </div>
            </form>
          )}

          <div className="card list">
            <h2 className="list-title">{t('suppliers.history')}</h2>
            {data.history.length === 0 && <p className="muted small list-empty">{t('guests.no_history')}</p>}
            {data.history.map((h) => (
              <div key={`${h.kind}-${h.id}`} className="list-row static">
                <div className="grow">
                  <strong>{h.kind === 'sale' ? (lang === 'tj' ? h.lines_tj : h.lines_ru) : t('guests.payment')}</strong>
                  <div className="muted small">{shortDate(h.date)} · {h.author_name}</div>
                </div>
                {h.method && <MethodBadge method={h.method} />}
                <Money dirams={h.kind === 'payment' ? -h.amount : h.amount} currency={false}
                  tone={h.kind === 'payment' ? 'income' : undefined} />
                {h.can_delete && (
                  <button type="button" className="icon-button" aria-label={t('guests.delete_payment')} disabled={busy}
                    onClick={async () => (await confirmDanger({ title: t('guests.delete_payment_confirm'), run: (hd) => api.del(`/guests/payments/${h.id}`, hd) })) && run(async () => {}, 'common.deleted')}>
                    <Icon name="close" size={18} />
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="grid-2">
            <button type="button" onClick={() => onEdit(g)}>{t('stock.edit')}</button>
            <button type="button" disabled={busy}
              onClick={() => run(() => api.patch(`/guests/${g.id}`, { is_active: !g.is_active }), g.is_active ? 'guests.hidden_done' : 'guests.shown_done')}>
              {t(g.is_active ? 'suppliers.hide' : 'suppliers.show')}
            </button>
          </div>
        </div>
      )}
    </Sheet>
  )
}
