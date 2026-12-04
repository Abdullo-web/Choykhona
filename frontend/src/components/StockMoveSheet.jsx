// Окно «Приход товара» / «Расход товара» / «Списание».
// Приход: цена за единицу, итого считается само, «Оплачено из кассы», фото чека.
// Списание: причина. Если на складе не хватает — сервер ответит «Недостаточно товара».
import { useEffect, useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDirams, formatQty, parseMoney, parseQty } from '../services/format'
import CheckNote from './CheckNote'
import { useCheckFirst } from '../hooks/useCheckFirst'

// Сколько считать «очень много» за один раз (вдруг лишний ноль)
const MANY = { kg: 100, l: 100, g: 20000, pcs: 500, pack: 100, box: 50, sack: 30 }
import { compressPhoto } from '../services/photo'
import MethodPicker from './MethodPicker'
import Segmented from './Segmented'
import Sheet from './Sheet'

const REASONS = ['spoiled', 'expired', 'broken']

export default function StockMoveSheet({ type, products, today, initialProductId, onClose, onSaved }) {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const active = products.filter((p) => p.is_active)
  const [form, setForm] = useState({
    product_id: initialProductId ?? active[0]?.id ?? '',
    qty: '', price: '', date: today, comment: '', paid: true, method: 'cash', photo: null,
    supplier_id: '', pay_mode: 'now', paid_now: '',
  })
  const [suppliers, setSuppliers] = useState([])
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }))
  const product = active.find((p) => p.id === Number(form.product_id))
  const unit = product ? t(`units.${product.unit}`) : ''
  const isIn = type === 'in'
  const withSupplier = isIn && form.supplier_id !== ''

  // Поставщики для прихода (без права «Поставщики» сервер отдаёт только имена)
  useEffect(() => {
    if (isIn) api.get('/suppliers/names').then(setSuppliers).catch(() => {})
  }, [isIn])

  const qty = parseQty(form.qty)
  const price = parseMoney(form.price)
  const total = isIn && qty && price !== null ? Math.round(Number(qty) * price) : null
  const paidNow = form.pay_mode === 'partial' ? parseMoney(form.paid_now) : null
  const debtPart = total !== null && paidNow !== null ? total - paidNow : null
  // Способ оплаты нужен, если что-то отдали сейчас
  const showMethod = withSupplier ? form.pay_mode !== 'debt' : form.paid
  const check = useCheckFirst()
  const checkKey = `${form.product_id}|${form.qty}|${form.price}|${type}`
  const warnings = () => {
    const list = []
    if (!product || !qty) return list
    const q = Number(qty)
    if (q >= (MANY[product.unit] ?? 100)) list.push(t('check.many', { qty: formatQty(q), unit }))
    if (!isIn && q > product.remaining) list.push(t('check.more_than_stock', { qty: formatQty(product.remaining), unit }))
    if (isIn && price && product.last_price) {
      const diff = Math.round(((price - product.last_price) / product.last_price) * 100)
      if (Math.abs(diff) >= 40) {
        list.push(t(diff > 0 ? 'check.price_up' : 'check.price_down', { pct: Math.abs(diff), last: formatDirams(product.last_price), unit }))
      }
    }
    if (total !== null && total >= 1000000) list.push(t('check.big_sum', { sum: formatDirams(total) }))
    return list
  }

  const pickPhoto = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      set('photo', await compressPhoto(file))
    } catch {
      setError({ code: 'photo_invalid' })
    }
  }

  const submit = async (e) => {
    e.preventDefault()
    if (!qty) return setError({ code: 'qty_invalid' })
    if (isIn && price === null) return setError({ code: 'price_required' })
    if (withSupplier && form.pay_mode === 'partial' && (paidNow === null || paidNow > total)) {
      return setError({ code: 'paid_now_invalid' })
    }
    if (!check.passes(warnings(), checkKey)) return
    setBusy(true)
    setError(null)
    try {
      await api.post('/stock/moves', {
        type, product_id: Number(form.product_id), qty,
        unit_price: isIn ? price : null,
        date: can('backdate') ? form.date : null,
        comment: form.comment,
        paid_from_cash: isIn && !withSupplier && form.paid,
        supplier_id: withSupplier ? Number(form.supplier_id) : null,
        pay_mode: form.pay_mode,
        paid_now: withSupplier && form.pay_mode === 'partial' ? paidNow : null,
        method: form.method,
        photo: isIn ? form.photo : null,
      })
      onSaved()
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t(`stock.title_${type}`)} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field">
          {t('stock.product')}
          <select value={form.product_id} onChange={(e) => set('product_id', e.target.value)} required>
            {active.map((p) => (
              <option key={p.id} value={p.id}>
                {localName(p)} · {formatQty(p.remaining)} {t(`units.${p.unit}`)}
              </option>
            ))}
          </select>
        </label>

        <div className={isIn ? 'grid-3' : 'grid-2'}>
          <label className="field">
            {t('stock.qty')}{unit && `, ${unit}`}
            <input inputMode="decimal" value={form.qty} autoFocus onChange={(e) => set('qty', e.target.value)} />
          </label>
          {isIn && (
            <label className="field">
              {t('stock.price_per', { unit })}
              <input inputMode="decimal" value={form.price} onChange={(e) => set('price', e.target.value)} />
            </label>
          )}
          {isIn ? (
            <div className="field">
              {t('stock.total')}
              <span className="num total-box">{total === null ? '—' : formatDirams(total)}</span>
            </div>
          ) : (
            can('backdate') && (
              <label className="field">
                {t('money.date')}
                <input type="date" value={form.date} max={today} onChange={(e) => set('date', e.target.value)} />
              </label>
            )
          )}
        </div>

        {isIn && can('backdate') && (
          <label className="field">
            {t('money.date')}
            <input type="date" value={form.date} max={today} onChange={(e) => set('date', e.target.value)} />
          </label>
        )}

        {type === 'writeoff' && (
          <div className="chips">
            {REASONS.map((r) => {
              const text = t(`stock.reason_${r}`)
              return (
                <button key={r} type="button" className={`chip ${form.comment === text ? 'active' : ''}`}
                  aria-pressed={form.comment === text} onClick={() => set('comment', text)}>
                  {text}
                </button>
              )
            })}
          </div>
        )}
        <label className="field">
          {t(type === 'writeoff' ? 'stock.reason' : 'money.comment')}
          <input value={form.comment} maxLength={200} onChange={(e) => set('comment', e.target.value)} />
        </label>

        {isIn && (
          <>
            <label className="field">
              {t('stock.supplier')}
              <select value={form.supplier_id} onChange={(e) => set('supplier_id', e.target.value)}>
                <option value="">{t('stock.no_supplier')}</option>
                {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </label>
            {withSupplier ? (
              <>
                <Segmented label={t('stock.how_paid')} value={form.pay_mode} onChange={(v) => set('pay_mode', v)} options={[
                  { value: 'now', label: t('stock.pay_now') },
                  { value: 'debt', label: t('stock.pay_debt') },
                  { value: 'partial', label: t('stock.pay_partial') },
                ]} />
                {form.pay_mode === 'partial' && (
                  <div className="grid-2 align-end">
                    <label className="field">
                      {t('stock.paid_now')}
                      <input inputMode="decimal" value={form.paid_now} onChange={(e) => set('paid_now', e.target.value)} />
                    </label>
                    <div className="debt-box">
                      {t('stock.on_credit')} <span className="num">{debtPart === null || debtPart < 0 ? '—' : formatDirams(debtPart)}</span>
                    </div>
                  </div>
                )}
                <p className="hint">{t(`stock.pay_hint_${form.pay_mode}`)}</p>
              </>
            ) : (
              <label className="check boxed">
                <input type="checkbox" checked={form.paid} onChange={(e) => set('paid', e.target.checked)} />
                {t('stock.paid_from_cash')}
              </label>
            )}
            {showMethod && <MethodPicker value={form.method} onChange={(m) => set('method', m)} label={t('money.how_paid_out')} />}
            <div className="photo-row">
              <label className="photo-button">
                <input type="file" accept="image/*" capture="environment" onChange={pickPhoto} hidden />
                {t(form.photo ? 'stock.photo_change' : 'stock.photo_add')}
              </label>
              {form.photo ? <img src={form.photo} alt={t('stock.photo')} className="photo-thumb" />
                : <span className="muted small">{t('stock.photo_hint')}</span>}
            </div>
          </>
        )}

        <CheckNote messages={check.visible(checkKey)} />
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className={`${type === 'in' ? 'income-button' : type === 'writeoff' ? 'expense-button' : 'primary'}`}
            disabled={busy || !product}>
            {check.visible(checkKey).length ? t('check.confirm') : t(`stock.save_${type}`)}
          </button>
        </div>
      </form>
    </Sheet>
  )
}
