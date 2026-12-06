// Окно «Чек»: строки с − / +, Итого, «Обед персонала», «Как заплатили» (и «В долг» с выбором гостя),
// «Взяли меньше» (гостю не хватило — сколько взяли и почему), гостей за столом, комментарий, «Продать».
import { useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDirams, formatPrice, parseMoney } from '../services/format'
import LoyaltyPicker from './LoyaltyPicker'
import { METHODS } from './MethodPicker'
import Sheet from './Sheet'

// Для счёта стола: readOnly — блюда не меняются здесь, submit(оплата) — закрыть счёт вместо новой продажи, title — «Стол 4».
export default function ReceiptSheet({ lines, onChangeQty, onClose, onSold, readOnly = false, submit = null, title = null }) {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const canCredit = can('guest_debts')
  const [staff, setStaff] = useState(false)
  const [method, setMethod] = useState('cash')
  const [guests, setGuests] = useState([])
  const [guestId, setGuestId] = useState('')
  const [newGuest, setNewGuest] = useState(null) // { name, phone } — форма «+ Новый гость»
  const [guestsCount, setGuestsCount] = useState('')
  const [comment, setComment] = useState('')
  const [card, setCard] = useState(null) // карта гостя — штампы за блюда
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [given, setGiven] = useState('') // «Гость дал» — для расчёта сдачи (наличные)
  const [less, setLess] = useState(false) // «Взяли меньше» открыто
  const [taken, setTaken] = useState('') // сколько реально взяли
  const [reason, setReason] = useState('') // почему меньше
  const credit = !staff && method === 'credit'
  const total = lines.reduce((sum, l) => sum + l.price * l.qty, 0)
  const paid = !staff && !credit
  const takenDirams = parseMoney(taken)
  const discount = paid && less && takenDirams != null && takenDirams < total ? total - takenDirams : 0
  const toPay = total - discount
  const takeLess = (amount) => { setLess(true); setTaken(formatDirams(amount)) }

  // Список гостей загружаем один раз — когда впервые выбрали «В долг».
  const [guestsLoaded, setGuestsLoaded] = useState(false)
  useEffect(() => {
    if (!credit || guestsLoaded) return
    setGuestsLoaded(true)
    api.get('/guests').then((d) => {
      setGuests(d.guests)
      if (d.guests.length) setGuestId((current) => current || String(d.guests[0].id))
    }).catch(() => {})
  }, [credit, guestsLoaded])

  const addGuest = async () => {
    if (!newGuest.name.trim()) return
    try {
      const g = await api.post('/guests', newGuest)
      setGuests((list) => [...list, g])
      setGuestId(String(g.id))
      setNewGuest(null)
    } catch (err) {
      setError(err)
    }
  }

  const sell = async () => {
    if (credit && !guestId) return setError({ code: 'guest_required' })
    if (discount && !reason.trim()) return setError({ code: 'discount_reason_required' })
    setBusy(true)
    setError(null)
    try {
      const payment = {
        kind: staff ? 'staff' : credit ? 'credit' : 'paid',
        method: staff || credit ? null : method,
        guest_id: credit ? Number(guestId) : null,
        guests_count: guestsCount ? Number(guestsCount) : null,
        comment,
        card_id: card && !staff ? card.id : null,
        received: discount ? toPay : null,
        discount_reason: discount ? reason.trim() : '',
      }
      const result = submit
        ? await submit(payment)
        : await api.post('/sales', { ...payment, lines: lines.map((l) => ({ dish_id: l.dish.id, half: l.half, qty: l.qty })) })
      onSold(result)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  const methods = canCredit ? [...METHODS, 'credit'] : METHODS

  return (
    <Sheet title={title ?? t('sale.receipt')} onClose={onClose}>
      <div className="stack">
        <div className="receipt-lines">
          {lines.map((l) => (
            <div key={l.key} className="receipt-line">
              <div className="grow">
                <strong>{localName(l.dish)}{l.half && ' ½'}</strong>
                <div className="muted small">{formatPrice(l.price)} {t('common.som')}</div>
              </div>
              {readOnly ? <span className="num step-value">×{l.qty}</span> : (
                <>
                  <button type="button" className="step" aria-label={t('menu.less')} onClick={() => onChangeQty(l.key, l.qty - 1)}>−</button>
                  <span className="num step-value">{l.qty}</span>
                  <button type="button" className="step" aria-label={t('menu.more')} onClick={() => onChangeQty(l.key, l.qty + 1)}>+</button>
                </>
              )}
            </div>
          ))}
          <div className="row-between receipt-total">
            <strong>{t('sale.total')}</strong>
            <span className="num">
              {discount > 0 && <s className="muted small">{formatDirams(total)}</s>}{' '}
              {staff ? '0,00' : formatDirams(toPay)} {t('common.som')}
            </span>
          </div>
          {discount > 0 && (
            <div className="row-between discount-line"><span>{t('sale.discount')}</span><span className="num">−{formatDirams(discount)} {t('common.som')}</span></div>
          )}
        </div>

        <label className="check boxed staff-box">
          <input type="checkbox" checked={staff} onChange={(e) => setStaff(e.target.checked)} />
          <span><strong>{t('sale.staff_lunch')}</strong><span className="hint block">{t('sale.staff_hint')}</span></span>
        </label>

        {!staff && (
          <div className="field">
            {t('money.how_paid_in')}
            <div className="method-grid" role="group" aria-label={t('money.how_paid_in')}>
              {methods.map((m) => (
                <button key={m} type="button" aria-pressed={method === m}
                  className={`chip ${method === m ? (m === 'credit' ? 'active chip-credit' : 'active') : m === 'credit' ? 'chip-credit-outline' : ''}`}
                  onClick={() => setMethod(m)}>
                  {m === 'credit' ? t('sale.credit') : t(`methods.${m}`)}
                </button>
              ))}
            </div>
          </div>
        )}

        {!staff && method === 'cash' && total > 0 && (
          <div className="change-box">
            <label className="field">{t('sale.given')}
              <input inputMode="decimal" value={given} placeholder={formatDirams(total)}
                onChange={(e) => setGiven(e.target.value)} />
            </label>
            <div className="chips">
              {[...new Set([total, ...[1000, 2000, 5000, 10000, 20000].map((step) => Math.ceil(total / step) * step)])]
                .filter((v) => v >= total).slice(0, 4).map((v) => (
                  <button key={v} type="button" className="chip" onClick={() => setGiven(formatDirams(v))}>{formatDirams(v)}</button>
                ))}
            </div>
            {(() => {
              const g = parseMoney(given)
              if (g == null) return null
              const change = g - total
              return change >= 0
                ? <p className="change-result">{t('sale.change')}: <strong className="num">{formatDirams(change)} {t('common.som')}</strong></p>
                : (
                  <div className="stack-tight">
                    <p className="change-result tone-expense">{t('sale.not_enough', { sum: formatDirams(-change) })}</p>
                    {!less && <button type="button" className="dashed" onClick={() => takeLess(g)}>{t('sale.take_less', { sum: formatDirams(g) })}</button>}
                  </div>
                )
            })()}
          </div>
        )}

        {paid && total > 0 && (
          less ? (
            <div className="card stack-tight less-box">
              <label className="field">{t('sale.taken')}
                <input inputMode="decimal" value={taken} placeholder={formatDirams(total)} onChange={(e) => setTaken(e.target.value)} />
              </label>
              <div className="field">
                {t('sale.why_less')}
                <div className="chips">
                  {['reason_regular', 'reason_short', 'reason_round', 'reason_owner'].map((k) => (
                    <button key={k} type="button" className={`chip ${reason === t(`sale.${k}`) ? 'active' : ''}`}
                      onClick={() => setReason(t(`sale.${k}`))}>{t(`sale.${k}`)}</button>
                  ))}
                </div>
                <input value={reason} maxLength={80} placeholder={t('sale.reason_other')} onChange={(e) => setReason(e.target.value)} />
              </div>
              <button type="button" className="link-like" onClick={() => { setLess(false); setTaken(''); setReason('') }}>{t('sale.less_cancel')}</button>
            </div>
          ) : (
            <button type="button" className="link-like" onClick={() => setLess(true)}>{t('sale.less_open')}</button>
          )
        )}

        {credit && (
          <div className="stack-tight">
            {!newGuest ? (
              <div className="guest-row">
                <label className="field grow">
                  {t('sale.guest')}
                  <select value={guestId} onChange={(e) => setGuestId(e.target.value)}>
                    {!guests.length && <option value="">{t('sale.no_guests')}</option>}
                    {guests.map((g) => <option key={g.id} value={g.id}>{g.name}{g.phone && ` · ${g.phone}`}</option>)}
                  </select>
                </label>
                <button type="button" className="dashed" onClick={() => setNewGuest({ name: '', phone: '' })}>{t('sale.new_guest')}</button>
              </div>
            ) : (
              <div className="card stack-tight new-guest">
                <div className="grid-2">
                  <label className="field">{t('suppliers.name')}
                    <input value={newGuest.name} autoFocus maxLength={80} onChange={(e) => setNewGuest({ ...newGuest, name: e.target.value })} />
                  </label>
                  <label className="field">{t('suppliers.phone')}
                    <input type="tel" value={newGuest.phone} maxLength={30} onChange={(e) => setNewGuest({ ...newGuest, phone: e.target.value })} />
                  </label>
                </div>
                <div className="grid-2">
                  <button type="button" onClick={() => setNewGuest(null)}>{t('common.cancel')}</button>
                  <button type="button" className="primary" onClick={addGuest}>{t('sale.add_guest')}</button>
                </div>
              </div>
            )}
          </div>
        )}

        <LoyaltyPicker lines={lines} staff={staff} card={card} onChange={setCard} />

        <div className="grid-date">
          <label className="field">
            {t('sale.guests_count')}
            <input inputMode="numeric" value={guestsCount} placeholder={t('sale.optional')}
              onChange={(e) => setGuestsCount(e.target.value.replace(/\D/g, ''))} />
          </label>
          <label className="field">
            {t('money.comment')}
            <input value={comment} maxLength={200} placeholder={t('sale.comment_example')} onChange={(e) => setComment(e.target.value)} />
          </label>
        </div>

        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button type="button" className="primary big" disabled={busy || !lines.length} onClick={sell}>{t('sale.sell')}</button>
        </div>
      </div>
    </Sheet>
  )
}
