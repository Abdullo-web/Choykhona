// «Зарплата»: у каждого сотрудника — оклад, начислено, выдано (авансы и зарплата), удержания и сколько ему
// ещё должны. Аванс и выдача сразу пишутся расходом «Зарплата» в «Деньги».
import { useCallback, useEffect, useState } from 'react'
import MethodPicker from '../components/MethodPicker'
import Money from '../components/Money'
import Sheet from '../components/Sheet'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useDanger } from '../hooks/useDanger'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatDirams, parseMoney } from '../services/format'

const KINDS = ['accrual', 'advance', 'payment', 'penalty']

function EntrySheet({ employee, kind, onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const suggested = kind === 'accrual' ? employee.salary_month : kind === 'payment' && employee.balance > 0 ? employee.balance : null
  const [amount, setAmount] = useState(suggested ? formatDirams(suggested).replace(/\s/g, ' ') : '')
  const [method, setMethod] = useState('cash')
  const [comment, setComment] = useState('')
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const paidOut = kind === 'advance' || kind === 'payment'

  const save = async (e) => {
    e.preventDefault()
    const dirams = parseMoney(amount)
    if (!dirams) return setError({ code: 'amount_required' })
    setBusy(true)
    try {
      onSaved(await api.post(`/payroll/${employee.user_id}/entries`, { kind, amount: dirams, comment, method: paidOut ? method : null }))
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={`${t(`payroll.k_${kind}`)} · ${employee.name}`} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <label className="field">{t('money.amount')}
          <input inputMode="decimal" value={amount} autoFocus onChange={(e) => setAmount(e.target.value)} />
        </label>
        {paidOut && <MethodPicker value={method} onChange={setMethod} />}
        <label className="field">{t('money.comment')}
          <input value={comment} maxLength={200} placeholder={t(`payroll.example_${kind}`)} onChange={(e) => setComment(e.target.value)} />
        </label>
        {paidOut && <p className="hint">{t('payroll.to_money')}</p>}
        {error && <p className="alert">{errorText(error)}</p>}
        <button className="primary big" disabled={busy}>{t('common.save')}</button>
      </form>
    </Sheet>
  )
}

function EmployeeSheet({ userId, onClose, onChanged }) {
  const confirmDanger = useDanger()
  const { t } = useI18n()
  const errorText = useErrorText()
  const [data, setData] = useState(null)
  const [entry, setEntry] = useState(null)
  const [salary, setSalary] = useState(null) // редактирование оклада
  const [error, setError] = useState(null)

  useEffect(() => {
    api.get(`/payroll/${userId}`).then(setData).catch(setError)
  }, [userId])

  const update = (d) => { setData(d); onChanged() }

  if (!data) return <Sheet title={t('payroll.title')} onClose={onClose}>{error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>}</Sheet>

  return (
    <Sheet title={data.name} onClose={onClose}>
      <div className="stack">
        <div className={`card stat ${data.balance > 0 ? 'ink-card' : ''}`}>
          <span className="muted small">{t(data.balance >= 0 ? 'payroll.owe' : 'payroll.overpaid')}</span>
          <span className="num shift-big">{formatDirams(Math.abs(data.balance))} {t('common.som')}</span>
        </div>
        <div className="stat-row">
          <div><span className="num">{formatDirams(data.accrued)}</span><span>{t('payroll.accrued')}</span></div>
          <div><span className="num">{formatDirams(data.paid)}</span><span>{t('payroll.paid')}</span></div>
          <div><span className="num">{formatDirams(data.penalties)}</span><span>{t('payroll.penalties')}</span></div>
        </div>
        {salary == null ? (
          <button type="button" className="row-between plain-button" onClick={() => setSalary(data.salary_month ? formatDirams(data.salary_month) : '')}>
            <span>{t('payroll.salary')}</span><strong>{data.salary_month ? `${formatDirams(data.salary_month)} ${t('common.som')}` : t('payroll.not_set')} ✎</strong>
          </button>
        ) : (
          <form className="guest-row" onSubmit={async (e) => {
            e.preventDefault()
            try { update(await api.put(`/payroll/${data.user_id}/salary`, { salary_month: parseMoney(salary) || null })); setSalary(null) } catch (err) { setError(err) }
          }}>
            <label className="field grow">{t('payroll.salary')}<input inputMode="decimal" value={salary} autoFocus onChange={(e) => setSalary(e.target.value)} /></label>
            <button className="primary">{t('common.save')}</button>
          </form>
        )}
        <div className="grid-2">
          {KINDS.map((k) => (
            <button key={k} type="button" className={k === 'payment' ? 'primary' : k === 'penalty' ? 'danger' : ''} onClick={() => setEntry(k)}>{t(`payroll.k_${k}`)}</button>
          ))}
        </div>
        {error && <p className="alert">{errorText(error)}</p>}
        <div className="card list">
          {data.entries.length === 0 && <p className="muted small list-empty">{t('payroll.no_entries')}</p>}
          {data.entries.map((e) => (
            <div key={e.id} className="list-row static">
              <div className="grow">
                <strong>{t(`payroll.k_${e.kind}`)}</strong>
                <div className="muted small">{e.date.split('-').reverse().join('.')}{e.method && ` · ${t(`methods.${e.method}`)}`}{e.comment && ` · ${e.comment}`}</div>
              </div>
              <Money dirams={e.kind === 'accrual' ? e.amount : -e.amount} sign tone={e.kind === 'accrual' ? 'income' : 'expense'} currency={false} />
              <button type="button" className="icon-button" aria-label={t('common.delete')}
                onClick={() => confirmDanger({ title: t('payroll.delete_confirm'), run: (h) => api.del(`/payroll/entries/${e.id}`, h) }).then((r) => r && r !== true && update(r))}>×</button>
            </div>
          ))}
        </div>
      </div>
      {entry && <EntrySheet employee={data} kind={entry} onClose={() => setEntry(null)} onSaved={(d) => { setEntry(null); update(d) }} />}
    </Sheet>
  )
}

export default function PayrollPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [rows, setRows] = useState(null)
  const [opened, setOpened] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => api.get('/payroll').then(setRows).catch(setError), [])
  useEffect(() => {
    load()
  }, [load])

  if (error && !rows) return <p className="alert">{errorText(error)}</p>
  if (!rows) return <p className="muted">{t('common.loading')}</p>
  const owe = rows.reduce((s, r) => s + Math.max(0, r.balance), 0)

  return (
    <section className="stack">
      <div className="card stat ink-card">
        <span className="muted small">{t('payroll.owe_all')}</span>
        <span className="num shift-big">{formatDirams(owe)} {t('common.som')}</span>
      </div>
      <p className="hint">{t('payroll.hint')}</p>
      {rows.length === 0 && <p className="card muted center-text">{t('payroll.empty')}</p>}
      {rows.length > 0 && (
        <div className="card list">
          {rows.map((r) => (
            <button key={r.user_id} type="button" className="list-row" onClick={() => setOpened(r.user_id)}>
              <div className="avatar">{r.name.charAt(0).toUpperCase()}</div>
              <div className="grow">
                <strong>{r.name}</strong>
                <div className="muted small">
                  {r.salary_month ? t('payroll.salary_short', { sum: formatDirams(r.salary_month) }) : t('payroll.not_set')}
                  {r.advances_this_month > 0 && ` · ${t('payroll.advances_month', { sum: formatDirams(r.advances_this_month) })}`}
                </div>
              </div>
              <span className={`num small ${r.balance > 0 ? 'tone-expense' : r.balance < 0 ? 'tone-income' : 'muted'}`}>
                {r.balance === 0 ? '0' : `${r.balance > 0 ? '' : '−'}${formatDirams(Math.abs(r.balance))}`}
              </span>
            </button>
          ))}
        </div>
      )}
      {opened && <EmployeeSheet userId={opened} onClose={() => { setOpened(null); load() }} onChanged={() => { load(); toast(t('common.saved')) }} />}
    </section>
  )
}
