// Раздел «Деньги» — просто: одна большая цифра «сколько заработали», откуда пришло и куда ушло (по 3 строки),
// кнопки «+ Доход» / «− Расход». Все записи — в «Подробнее», по страницам (15 строк), продажи дня — одной строкой.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { dayTitle, Expand } from '../components/DayGroup'
import Icon from '../components/Icon'
import { MethodBadge } from '../components/MethodPicker'
import Money from '../components/Money'
import MoneySheet from '../components/MoneySheet'
import PeriodFilter, { periodFor } from '../components/PeriodFilter'
import Segmented from '../components/Segmented'
import TransactionSheet from '../components/TransactionSheet'
import ShiftSheet from '../components/ShiftSheet'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatDirams } from '../services/format'

const PAGE = 15
const TOP = 3

// Суммы по категориям: [{ name, amount }], большие первыми
function byCategory(items, type, lang) {
  const sums = new Map()
  for (const x of items) {
    if (x.type !== type) continue
    const name = x.source === 'sale' ? null : (lang === 'tj' ? x.category_tj : x.category_ru)
    const key = name ?? '__sales'
    sums.set(key, (sums.get(key) ?? 0) + x.amount)
  }
  return [...sums.entries()].map(([name, amount]) => ({ name, amount })).sort((a, b) => b.amount - a.amount)
}

// Строки для «Подробнее»: продажи одного дня — одна строка, остальное — как есть
function detailRows(items) {
  const rows = []
  const salesOfDay = new Map()
  for (const x of items) {
    if (x.source === 'sale') {
      let row = salesOfDay.get(x.date)
      if (!row) {
        row = { kind: 'sales', date: x.date, key: `s${x.date}`, items: [] }
        salesOfDay.set(x.date, row)
        rows.push(row)
      }
      row.items.push(x)
    } else {
      rows.push({ kind: 'item', date: x.date, key: x.id, item: x })
    }
  }
  return rows
}

function Breakdown({ title, rows, tone, salesLabel }) {
  const { t } = useI18n()
  if (rows.length === 0) return null
  const top = rows.slice(0, TOP)
  const rest = rows.slice(TOP).reduce((s, r) => s + r.amount, 0)
  return (
    <div className="money-break">
      <span className="muted small">{title}</span>
      {top.map((r) => (
        <div key={r.name} className="row-between">
          <span className="ellipsis">{r.name === '__sales' ? salesLabel : r.name}</span>
          <Money dirams={r.amount} tone={tone} currency={false} />
        </div>
      ))}
      {rest > 0 && (
        <div className="row-between muted">
          <span>{t('money.other_cats', { n: rows.length - TOP })}</span>
          <Money dirams={rest} currency={false} />
        </div>
      )}
    </div>
  )
}

export default function MoneyPage() {
  const { t, lang, formatDay } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { can } = useAuth()
  const canReports = can('reports')
  const canShift = can('money.create')
  const full = can('money.view_all') // кассир без этого права видит только смену, кнопки и свои записи за сегодня
  const [period, setPeriod] = useState(() => periodFor('today'))
  const [data, setData] = useState(null)
  const [balances, setBalances] = useState(null)
  const [categories, setCategories] = useState([])
  const [error, setError] = useState(null)
  const [newType, setNewType] = useState(null) // 'income' | 'expense' — открыто окно
  const [opened, setOpened] = useState(null) // открытая запись
  const [shift, setShift] = useState(false) // окно «Открыть / Закрыть смену»
  const [current, setCurrent] = useState(null) // открытая смена (или { open: false })
  const [details, setDetails] = useState(false) // «Подробнее» открыто
  const [type, setType] = useState('all') // фильтр в «Подробнее»
  const [page, setPage] = useState(0)

  const load = useCallback(async () => {
    setError(null)
    try {
      setData(await api.get(`/money?date_from=${period.from}&date_to=${period.to}`))
      if (canReports) setBalances(await api.get('/money/balances'))
      if (canShift) setCurrent(await api.get('/shifts/current'))
    } catch (err) {
      setError(err)
    }
  }, [period.from, period.to, canReports, canShift])

  useEffect(() => { load() }, [load])
  useEffect(() => { api.get('/categories').then(setCategories).catch(() => {}) }, [])
  useEffect(() => { setPage(0) }, [period.from, period.to, type])

  const items = useMemo(() => data?.items ?? [], [data])
  const income = data?.totals?.income ?? items.filter((x) => x.type === 'income').reduce((s, x) => s + x.amount, 0)
  const expense = data?.totals?.expense ?? items.filter((x) => x.type === 'expense').reduce((s, x) => s + x.amount, 0)
  const net = income - expense
  const rows = useMemo(() => detailRows(type === 'all' ? items : items.filter((x) => x.type === type)), [items, type])
  const pages = Math.max(1, Math.ceil(rows.length / PAGE))
  const pageRows = rows.slice(page * PAGE, page * PAGE + PAGE)
  const cash = balances?.find((b) => b.method === 'cash')

  const afterChange = (text) => {
    setNewType(null)
    setOpened(null)
    toast(t(text))
    load()
  }

  const itemRow = (item, showDate) => {
    const isIncome = item.type === 'income'
    const time = new Date(item.created_at).toTimeString().slice(0, 5)
    return (
      <button key={item.id} type="button" className="list-row" onClick={() => setOpened(item)}>
        <div className="grow">
          <strong>{lang === 'tj' ? item.category_tj : item.category_ru}</strong>
          <div className="muted small ellipsis">
            {showDate && `${dayTitle(item.date, t, formatDay)} · `}{time} · {item.author_name}{item.comment && ` · ${item.comment}`}
          </div>
        </div>
        <MethodBadge method={item.method} />
        <Money dirams={isIncome ? item.amount : -item.amount} sign tone={isIncome ? 'income' : 'expense'} currency={false} />
      </button>
    )
  }

  return (
    <section className="stack money-page">
      {current && (
        current.open ? (
          <div className="card shift-card">
            <div className="row-between">
              <strong>{t('shift.is_open')}</strong>
              <span className="muted small">{current.opened_by_name} · {new Date(current.opened_at).toTimeString().slice(0, 5)}</span>
            </div>
            {current.full && <div className="shift-card-nums">
              <span><span className="muted small block">{t('shift.opening')}</span><Money dirams={current.opening} currency={false} /></span>
              <span><span className="muted small block">{t('shift.earned_cash')}</span><Money dirams={current.cash_in - current.cash_out} sign tone="income" currency={false} /></span>
              <span><span className="muted small block">{t('shift.expected')}</span><strong><Money dirams={current.expected} currency={false} /></strong></span>
            </div>}
            <button type="button" className="ink" onClick={() => setShift(true)}>{t('shift.title')}</button>
          </div>
        ) : (
          <div className="card shift-card closed">
            <strong>{t('shift.not_open')}</strong>
            <span className="muted small">{t('shift.not_open_hint')}</span>
            <button type="button" className="primary" onClick={() => setShift(true)}>{t('shift.open')}</button>
          </div>
        )
      )}

      {full && <PeriodFilter value={period} onChange={setPeriod} />}

      {error && <p className="alert">{errorText(error)}</p>}
      {!data && !error && <p className="muted">{t('common.loading')}</p>}

      {data && full && (
        <div className="card money-hero">
          <span className="muted">{t(net >= 0 ? 'money.earned' : 'money.minus')}</span>
          <Money dirams={net} sign={net < 0} tone={net < 0 ? 'expense' : undefined} className="money-hero-sum" />
          <div className="money-hero-split">
            <span><span className="muted small block">{t('money.came')}</span><Money dirams={income} tone="income" currency={false} /></span>
            <span><span className="muted small block">{t('money.went')}</span><Money dirams={expense} tone="expense" currency={false} /></span>
            {cash && (
              <span><span className="muted small block">{t('methods.balance_cash')}</span><Money dirams={cash.amount} currency={false} /></span>
            )}
          </div>
        </div>
      )}

      {can('money.create') && (
        <div className="grid-2">
          <button type="button" className="outline-income big" disabled={!categories.length || !data} onClick={() => setNewType('income')}>
            + {t('money.income')}
          </button>
          <button type="button" className="outline-expense big" disabled={!categories.length || !data} onClick={() => setNewType('expense')}>
            − {t('money.expense')}
          </button>
        </div>
      )}

      {data && items.length === 0 && <p className="card muted center-text">{t(full ? 'money.empty' : 'home.no_records')}</p>}
      {data && !full && items.length > 0 && (
        <div className="card list">
          <h2 className="list-title">{t('home.my_today')}</h2>
          {items.map((item) => itemRow(item, false))}
        </div>
      )}
      {data && full && items.length > 0 && (
        <div className="card money-breaks">
          <Breakdown title={t('money.where_from')} rows={byCategory(items, 'income', lang)} tone="income" salesLabel={t('money.sales')} />
          <Breakdown title={t('money.where_to')} rows={byCategory(items, 'expense', lang)} tone="expense" salesLabel={t('money.sales')} />
        </div>
      )}

      {data && full && items.length > 0 && (
        <button type="button" className="money-more" aria-expanded={details} onClick={() => setDetails(!details)}>
          <span className="grow">{t(details ? 'money.hide_details' : 'money.details', { n: items.length })}</span>
          <span className="day-group-arrow" aria-hidden="true">▾</span>
        </button>
      )}

      {details && data && (
        <div className="stack-tight">
          <Segmented label={t('money.type')} value={type} onChange={setType} options={[
            { value: 'all', label: t('money.all') },
            { value: 'income', label: t('money.incomes') },
            { value: 'expense', label: t('money.expenses') },
          ]} />
          <div className="card list">
            {pageRows.length === 0 && <p className="muted center-text">{t('money.empty')}</p>}
            {pageRows.map((row, i) => {
              const newDay = i === 0 || pageRows[i - 1].date !== row.date
              const header = newDay && period.from !== period.to
                ? <div key={`h${row.key}`} className="money-day">{dayTitle(row.date, t, formatDay)}</div> : null
              if (row.kind === 'item') return [header, itemRow(row.item, false)]
              const sum = row.items.reduce((s, x) => s + x.amount, 0)
              const byMethod = {}
              row.items.forEach((x) => { byMethod[x.method] = (byMethod[x.method] ?? 0) + x.amount })
              return [header, (
                <Expand key={row.key} head={<>
                  <span className="move-badge move-in"><Icon name="sale" size={18} /></span>
                  <div className="grow">
                    <strong>{t('money.sales_day', { n: row.items.length })}</strong>
                    <div className="muted small ellipsis">
                      {Object.entries(byMethod).sort((a, b) => b[1] - a[1]).map(([m, v]) => `${t(`methods_short.${m}`)} ${formatDirams(v)}`).join(' · ')}
                    </div>
                  </div>
                  <Money dirams={sum} sign tone="income" currency={false} />
                </>}>
                  {row.items.map((x) => itemRow(x, false))}
                </Expand>
              )]
            })}
          </div>
          {pages > 1 && (
            <div className="pager">
              <button type="button" disabled={page === 0} onClick={() => setPage(page - 1)}>← {t('money.prev')}</button>
              <span className="muted">{t('money.page', { p: page + 1, n: pages })}</span>
              <button type="button" disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>{t('money.next')} →</button>
            </div>
          )}
        </div>
      )}

      {shift && current && (
        <ShiftSheet current={current} onClose={() => setShift(false)} onDone={(kind, s) => {
          setShift(false)
          load()
          if (kind === 'open') toast(t('shift.opened_done'))
          else if (s.difference == null) toast(t('shift.closed_blind'))
          else toast(s.difference === 0 ? t('shift.done_ok') : t(s.difference < 0 ? 'shift.done_short' : 'shift.done_over', { sum: formatDirams(Math.abs(s.difference)) }))
        }} />
      )}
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
