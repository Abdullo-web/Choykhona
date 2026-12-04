// Окно «Новый доход / Новый расход»: сумма, категория, способ оплаты, дата, комментарий.
// Без права «Задним числом» поля даты нет — запись идёт сегодняшним днём.
import { useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import CheckNote from './CheckNote'
import { useCheckFirst } from '../hooks/useCheckFirst'
import { formatDirams, parseMoney } from '../services/format'

const BIG = 1000000 // 10 000 сом. — спросить «верно?»
import MethodPicker from './MethodPicker'
import Sheet from './Sheet'

export default function MoneySheet({ type, categories, today, onClose, onSaved }) {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const own = categories.filter((c) => c.type === type)
  const [form, setForm] = useState({ amount: '', category_id: own[0]?.id ?? null, method: 'cash', date: today, comment: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }))
  const income = type === 'income'
  const check = useCheckFirst()
  const checkKey = `${form.amount}|${form.category_id}`

  const submit = async (e) => {
    e.preventDefault()
    const amount = parseMoney(form.amount)
    if (!amount) return setError({ code: 'amount_invalid' })
    const warn = amount >= BIG ? [t('check.big_sum', { sum: formatDirams(amount) })] : []
    if (!check.passes(warn, checkKey)) return
    setBusy(true)
    setError(null)
    try {
      await api.post('/money', {
        type, amount, category_id: form.category_id, method: form.method,
        date: can('backdate') ? form.date : null, comment: form.comment,
      })
      onSaved()
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t(income ? 'money.new_income' : 'money.new_expense')} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field">
          {t('money.amount')}
          <input className={`num amount-input tone-${income ? 'income' : 'expense'}`} inputMode="decimal" autoFocus
            placeholder="0,00" value={form.amount} onChange={(e) => set('amount', e.target.value)} />
        </label>

        <div className="field">
          {t('money.category')}
          <div className="chips" role="group" aria-label={t('money.category')}>
            {own.map((c) => (
              <button key={c.id} type="button" aria-pressed={form.category_id === c.id}
                className={`chip ${form.category_id === c.id ? `active ${income ? 'chip-income' : 'chip-expense'}` : ''}`}
                onClick={() => set('category_id', c.id)}>
                {localName(c)}
              </button>
            ))}
          </div>
        </div>

        <MethodPicker value={form.method} onChange={(m) => set('method', m)}
          label={t(income ? 'money.how_paid_in' : 'money.how_paid_out')} />

        <div className={can('backdate') ? 'grid-date' : ''}>
          {can('backdate') && (
            <label className="field">
              {t('money.date')}
              <input type="date" value={form.date} max={today} required onChange={(e) => set('date', e.target.value)} />
            </label>
          )}
          <label className="field">
            {t('money.comment')}
            <input value={form.comment} maxLength={200} onChange={(e) => set('comment', e.target.value)} />
          </label>
        </div>

        <CheckNote messages={check.visible(checkKey)} />
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className={income ? 'income-button' : 'expense-button'} disabled={busy || !form.category_id}>
            {check.visible(checkKey).length ? t('check.confirm') : t(income ? 'money.save_income' : 'money.save_expense')}
          </button>
        </div>
      </form>
    </Sheet>
  )
}
