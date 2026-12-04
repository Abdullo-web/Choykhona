// Раздел «Отчёты» (право «reports»): период и 9 блоков — итоги, по дням, способы оплаты, категории,
// сотрудники, прибыль по блюдам, часы пик, дни недели, склад за период.
import { useEffect, useState } from 'react'
import ExcelButton from '../components/ExcelButton'
import Money from '../components/Money'
import PeriodFilter, { periodFor } from '../components/PeriodFilter'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useSettings } from '../hooks/useSettings'
import { api } from '../services/api'
import { formatQty } from '../services/format'

const pct = (value, max) => `${max ? Math.max(2, Math.round((value / max) * 100)) : 0}%`

function Block({ title, children, hint }) {
  return (
    <div className="card stack-tight report-block">
      <h2>{title}</h2>
      {children}
      {hint && <p className="hint">{hint}</p>}
    </div>
  )
}

function ShareList({ rows, nameOf, tone }) {
  const { t } = useI18n()
  if (!rows.length) return <p className="muted small">{t('reports.no_data')}</p>
  return rows.map((r) => (
    <div key={r.key} className="share-row">
      <div className="row-between small">
        <span>{nameOf(r)}</span>
        <span><Money dirams={r.amount} currency={false} tone={tone} /> <span className="muted">· {r.share}%</span></span>
      </div>
      <div className="bar-track"><div className={`bar bar-${tone ?? 'accent'}`} style={{ width: `${r.share}%` }} /></div>
    </div>
  ))
}

export default function ReportsPage() {
  const { t, lang, localName } = useI18n()
  const errorText = useErrorText()
  const { amountsHidden } = useSettings()
  const [period, setPeriod] = useState(() => periodFor('week'))
  const [rep, setRep] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    setError(null)
    api.get(`/reports?date_from=${period.from}&date_to=${period.to}`).then(setRep).catch(setError)
  }, [period.from, period.to])

  const weekdays = t('reports.weekdays').split(',')
  const maxDay = rep ? Math.max(1, ...rep.days.map((d) => Math.max(d.income, d.expense))) : 1
  const maxHour = rep ? Math.max(1, ...rep.hours.map((h) => h.checks)) : 1
  const maxWeek = rep ? Math.max(1, ...rep.weekdays.map((w) => w.avg_checks)) : 1
  const shortDate = (iso) => iso.split('-').reverse().slice(0, 2).join('.')
  const name = (row) => (lang === 'tj' ? row.name_tj : row.name_ru)

  return (
    <section className="stack">
      <PeriodFilter value={period} onChange={setPeriod} />
      <ExcelButton from={period.from} to={period.to} />
      {error && <p className="alert">{errorText(error)}</p>}
      {!rep && !error && <p className="muted">{t('common.loading')}</p>}
      {rep && (
        <>
          {/* 1. Итоги */}
          <div className="grid-2">
            <div className="card stat"><span className="muted small">{t('reports.income', { n: rep.totals.income_count })}</span>
              <Money dirams={rep.totals.income} tone="income" currency={false} /></div>
            <div className="card stat"><span className="muted small">{t('reports.expense', { n: rep.totals.expense_count })}</span>
              <Money dirams={rep.totals.expense} tone="expense" currency={false} /></div>
            <div className="card stat profit"><span className="muted small">{t('reports.profit')}</span>
              <Money dirams={rep.totals.profit} tone={rep.totals.profit < 0 ? 'expense' : undefined} currency={false} /></div>
            {rep.totals.stock_value != null ? (
              <div className="card stat"><span className="muted small">{t('stock.stock_value')}</span>
                <Money dirams={rep.totals.stock_value} currency={false} /></div>
            ) : <div />}
            <div className="card stat"><span className="muted small">{t('reports.checks')}</span>
              <span className="num">{rep.totals.checks}</span></div>
            <div className="card stat"><span className="muted small">{t('reports.avg_check')}</span>
              <Money dirams={rep.totals.avg_check} currency={false} /></div>
          </div>

          {/* 2. По дням */}
          <Block title={t('reports.by_days')}>
            <div className="legend small muted">
              <span><i className="bar-income" /> {t('money.income')}</span>
              <span><i className="bar-expense" /> {t('money.expense')}</span>
            </div>
            {rep.days.map((d) => (
              <div key={d.date} className="day-row">
                <span className="muted small">{shortDate(d.date)}</span>
                <div className="day-bars">
                  <div className="bar bar-income" style={{ width: amountsHidden ? '0' : pct(d.income, maxDay) }} />
                  <div className="bar bar-expense" style={{ width: amountsHidden ? '0' : pct(d.expense, maxDay) }} />
                </div>
                <Money dirams={d.profit} currency={false} tone={d.profit < 0 ? 'expense' : undefined} className="small" />
              </div>
            ))}
          </Block>

          {/* 3. Куда пришли деньги */}
          <Block title={t('reports.methods')}>
            <ShareList rows={rep.methods} nameOf={(r) => t(`methods.${r.key}`)} />
          </Block>

          {/* 4. Категории */}
          <Block title={t('reports.income_categories')}>
            <ShareList rows={rep.income_categories} nameOf={name} tone="income" />
          </Block>
          <Block title={t('reports.expense_categories')}>
            <ShareList rows={rep.expense_categories} nameOf={name} tone="expense" />
          </Block>

          {/* 5. По сотрудникам */}
          <Block title={t('reports.staff')}>
            {rep.staff.length === 0 ? <p className="muted small">{t('reports.no_data')}</p> : (
              <table className="report-table">
                <thead><tr><th>{t('reports.who')}</th><th>{t('money.income')}</th><th>{t('money.expense')}</th></tr></thead>
                <tbody>
                  {rep.staff.map((s) => (
                    <tr key={s.name}>
                      <td>{s.name}</td>
                      <td><Money dirams={s.income} currency={false} tone="income" /></td>
                      <td><Money dirams={s.expense} currency={false} tone="expense" /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Block>

          {/* 6. Прибыль по блюдам */}
          <Block title={t('reports.dishes')}>
            {rep.dishes.length === 0 ? <p className="muted small">{t('reports.no_sales')}</p> : (
              <table className="report-table">
                <thead><tr><th>{t('menu.dish')}</th><th>{t('reports.sold')}</th><th>{t('reports.revenue')}</th><th>{t('reports.profit_short')}</th></tr></thead>
                <tbody>
                  {rep.dishes.map((d, i) => (
                    <tr key={i}>
                      <td>{name(d)}</td>
                      <td>{formatQty(d.portions)}</td>
                      <td><Money dirams={d.revenue} currency={false} /></td>
                      <td><Money dirams={d.profit} currency={false} tone={d.profit < 0 ? 'expense' : 'income'} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            <div className="row-between small"><span>{t('reports.sold_on_credit')}</span><Money dirams={rep.sold_on_credit} /></div>
            <div className="row-between small muted">
              <span>{t('reports.staff_lunch', { n: rep.staff_lunch.count })}</span>
              <span>{t('reports.products_for')} <Money dirams={rep.staff_lunch.cost} /></span>
            </div>
          </Block>

          {/* 7. Часы пик */}
          <Block title={t('reports.peak_hours')} hint={rep.hours.length ? t('reports.peak_hint') : null}>
            {rep.hours.length === 0 ? <p className="muted small">{t('reports.no_sales')}</p> : (
              <div className="column-chart" role="img" aria-label={t('reports.peak_hours')}>
                {rep.hours.map((h) => (
                  <div key={h.hour} className="column">
                    <span className="column-value">{h.checks}</span>
                    <div className={`column-bar ${h.top ? 'top' : ''}`} style={{ height: pct(h.checks, maxHour) }} />
                    <span className="column-label">{h.hour}</span>
                  </div>
                ))}
              </div>
            )}
          </Block>

          {/* 8. По дням недели */}
          <Block title={t('reports.weekdays_title')}>
            <div className="column-chart week" role="img" aria-label={t('reports.weekdays_title')}>
              {rep.weekdays.map((w) => (
                <div key={w.weekday} className="column">
                  <span className="column-value">{String(w.avg_checks).replace('.', ',')}</span>
                  <div className="column-bar" style={{ height: pct(w.avg_checks, maxWeek) }} />
                  <span className="column-label">{weekdays[w.weekday]}</span>
                </div>
              ))}
            </div>
          </Block>

          {/* 9. Склад за период */}
          <Block title={t('reports.stock')}>
            {rep.stock.length === 0 ? <p className="muted small">{t('reports.no_data')}</p> : (
              <table className="report-table">
                <thead><tr><th>{t('stock.product')}</th><th>{t('reports.bought')}</th><th>{t('reports.used')}</th><th>{t('reports.written_off')}</th></tr></thead>
                <tbody>
                  {rep.stock.map((s, i) => (
                    <tr key={i}>
                      <td>{localName(s)}</td>
                      <td>{s.bought ? formatQty(s.bought) : '—'}</td>
                      <td>{s.used ? formatQty(s.used) : '—'}</td>
                      <td className={s.written_off ? 'tone-expense' : ''}>{s.written_off ? formatQty(s.written_off) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Block>
        </>
      )}
    </section>
  )
}
