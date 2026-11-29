// Раздел «Деньги»: балансы, фильтры, итоги, список доходов и расходов по дням.
import { useCallback, useEffect, useState } from 'react'
import { MethodBadge } from '../components/MethodPicker'
import Money from '../components/Money'
import MoneySheet from '../components/MoneySheet'
import PeriodFilter, { periodFor } from '../components/PeriodFilter'
import Segmented from '../components/Segmented'
import TransactionSheet from '../components/TransactionSheet'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

function groupByDate(items) {
  const groups = []
  for (const item of items) {
    const last = groups[groups.length - 1]
    if (last && last.date === item.date) last.items.push(item)
    else groups.push({ date: item.date, items: [item] })
  }
  return groups
}

export default function MoneyPage() {
  const { t, lang, formatDay } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { can } = useAuth()
  const canReports = can('reports')
  const [period, setPeriod] = useState(() => periodFor('today'))
  const [type, setType] = useState('all')
  const [data, setData] = useState(null)
  const [balances, setBalances] = useState(null)
  const [categories, setCategories] = useState([])
  const [error, setError] = useState(null)
  const [newType, setNewType] = useState(null) // 'income' | 'expense' — открыто окно
  const [opened, setOpened] = useState(null) // открытая запись

  const load = useCallback(async () => {
    setError(null)
    try {
      const typeParam = type === 'all' ? '' : `&type=${type}`
      setData(await api.get(`/money?date_from=${period.from}&date_to=${period.to}${typeParam}`))
      if (canReports) setBalances(await api.get('/money/balances'))
    } catch (err) {
      setError(err)
    }
  }, [period.from, period.to, type, canReports])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    api.get('/categories').then(setCategories).catch(() => {})
  }, [])

  const afterChange = (text) => {
    setNewType(null)
    setOpened(null)
    toast(t(text))
    load()
  }

  const dayTitle = (iso) => {
    const d = new Date(`${iso}T12:00:00`)
    const label = formatDay(d)
    return iso === data?.today ? `${t('money.today')}, ${label}` : label
  }

  return (
    <section className="stack">
      {balances && (
        <div className="card">
          <h2>{t('money.balances')}</h2>
          <div className="balance-list">
            {balances.map((b) => (
              <div key={b.method} className="row-between">
                <span>{t(`methods.balance_${b.method}`)}</span>
                <Money dirams={b.amount} tone={b.amount < 0 ? 'expense' : undefined} />
              </div>
            ))}
          </div>
        </div>
      )}

      <PeriodFilter value={period} onChange={setPeriod} />
      <Segmented label={t('money.type')} value={type} onChange={setType} options={[
        { value: 'all', label: t('money.all') },
        { value: 'income', label: t('money.incomes') },
        { value: 'expense', label: t('money.expenses') },
      ]} />

      {data?.totals && (
        <div className="grid-2">
          <div className="card stat">
            <span className="muted small">{t('money.income_count', { n: data.totals.income_count })}</span>
            <Money dirams={data.totals.income} tone="income" currency={false} />
          </div>
          <div className="card stat">
            <span className="muted small">{t('money.expense_count', { n: data.totals.expense_count })}</span>
            <Money dirams={data.totals.expense} tone="expense" currency={false} />
          </div>
        </div>
      )}

      {can('money.create') && (
        <div className="grid-2">
          <button type="button" className="outline-income" disabled={!categories.length || !data} onClick={() => setNewType('income')}>
            + {t('money.income')}
          </button>
          <button type="button" className="outline-expense" disabled={!categories.length || !data} onClick={() => setNewType('expense')}>
            − {t('money.expense')}
          </button>
        </div>
      )}

      {error && <p className="alert">{errorText(error)}</p>}
      {!data && !error && <p className="muted">{t('common.loading')}</p>}
      {data && data.items.length === 0 && <p className="card muted center-text">{t('money.empty')}</p>}
      {data && groupByDate(data.items).map((group) => (
        <div key={group.date} className="stack-tight">
          <h3 className="day-title">{dayTitle(group.date)}</h3>
          <div className="card list">
            {group.items.map((item) => {
              const income = item.type === 'income'
              const time = new Date(item.created_at).toTimeString().slice(0, 5)
              return (
                <button key={item.id} type="button" className="list-row" onClick={() => setOpened(item)}>
                  <div className="grow">
                    <strong>{lang === 'tj' ? item.category_tj : item.category_ru}</strong>
                    <div className="muted small ellipsis">
                      {time} · {item.author_name}{item.comment && ` · ${item.comment}`}
                    </div>
                  </div>
                  <MethodBadge method={item.method} />
                  <Money dirams={income ? item.amount : -item.amount} sign tone={income ? 'income' : 'expense'} currency={false} />
                </button>
              )
            })}
          </div>
        </div>
      ))}

      {newType && (
        <MoneySheet type={newType} categories={categories} today={data?.today}
          onClose={() => setNewType(null)} onSaved={() => afterChange('common.saved')} />
      )}
      {opened && (
        <TransactionSheet item={opened} onClose={() => setOpened(null)} onDeleted={() => afterChange('common.deleted')} />
      )}
    </section>
  )
}
