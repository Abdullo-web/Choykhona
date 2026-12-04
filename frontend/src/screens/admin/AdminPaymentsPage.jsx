// Оплаты подписок: по месяцам, кто сколько заплатил и до какого числа продлено.
import { useCallback, useEffect, useState } from 'react'
import Money from '../../components/Money'
import { useErrorText, useI18n } from '../../hooks/useI18n'
import { useToast } from '../../hooks/useToast'
import { api } from '../../services/api'
import { dmy } from './adminCommon'

export default function AdminPaymentsPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)
  const load = useCallback(() => api.get('/platform/payments').then(setRows).catch(setError), [])
  useEffect(() => { load() }, [load])
  if (error && !rows) return <p className="alert">{errorText(error)}</p>
  if (!rows) return <p className="muted">{t('common.loading')}</p>

  const months = {}
  rows.forEach((p) => { (months[p.date.slice(0, 7)] ??= []).push(p) })
  const monthName = (ym) => { const [y, m] = ym.split('-'); return new Date(Number(y), Number(m) - 1, 1).toLocaleDateString('ru-RU', { month: 'long', year: 'numeric' }) }

  return (
    <section className="stack">
      <p className="hint">{t('admin.payments_hint')}</p>
      {rows.length === 0 && <p className="card muted center-text">{t('admin.no_payments')}</p>}
      {Object.entries(months).map(([ym, list]) => (
        <div key={ym} className="stack-tight">
          <div className="row-between">
            <h3 className="day-title">{monthName(ym)}</h3>
            <Money dirams={list.reduce((s, p) => s + p.amount, 0)} tone="income" />
          </div>
          <div className="card list">
            {list.map((p) => (
              <div key={p.id} className="list-row static">
                <div className="grow">
                  <strong>{p.tenant_name}</strong>
                  <div className="muted small">{dmy(p.date)} · {t('admin.months_n', { n: p.months })} · {t(`methods.${p.method}`)} · {t('admin.until', { date: dmy(p.paid_until_after) })}{p.comment && ` · ${p.comment}`}</div>
                </div>
                <Money dirams={p.amount} tone="income" currency={false} />
                <button type="button" className="icon-button" aria-label={t('common.delete')}
                  onClick={() => window.confirm(t('admin.payment_delete')) && api.del(`/platform/payments/${p.id}`).then(() => { toast(t('common.deleted')); load() }).catch(setError)}>×</button>
              </div>
            ))}
          </div>
        </div>
      ))}
    </section>
  )
}
