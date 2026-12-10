// «Обзор» админки — список дел на сегодня: проверить новую чайхану, позвонить (подписка кончается / кончилась),
// узнать, почему давно нет продаж, ответить в чатах. Нажали строку — открылась нужная чайхана или чат.
// Ниже — коротко цифры (доход, сколько чайхан) и последние регистрации.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import Icon from '../../components/Icon'
import { useErrorText, useI18n } from '../../hooks/useI18n'
import { api } from '../../services/api'
import { formatDirams } from '../../services/format'
import { STATUS_TONE, statusText } from './adminCommon'

const TODO_ICON = { verify: 'search', soon: 'phone', expired: 'phone', inactive: 'clock', chat: 'chat' }
const TODO_TONE = { verify: 'trial', soon: 'warn', expired: 'bad', inactive: 'warn', chat: 'ok' }

export default function AdminOverviewPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => {
    api.get('/platform/overview').then(setData).catch(setError)
  }, [])
  if (error) return <p className="alert">{errorText(error)}</p>
  if (!data) return <p className="muted">{t('common.loading')}</p>

  const href = (x) => (x.kind === 'chat' ? '/admin/messages' : `/admin/tenants?open=${x.tenant_id}`)
  return (
    <section className="stack">
      <div className="card list">
        <h2 className="list-title">{t('admin.todo_title')}</h2>
        {data.todo.length === 0 && <p className="list-empty todo-ok">✓ {t('admin.todo_empty')}</p>}
        {data.todo.map((x, i) => (
          <Link key={`${x.kind}-${x.tenant_id ?? i}`} href={href(x)} className="list-row todo-row">
            <span className={`todo-icon status-${TODO_TONE[x.kind]}`}><Icon name={TODO_ICON[x.kind]} size={18} /></span>
            <span className="grow">
              <strong>{t(`admin.todo_${x.kind}`, { name: x.tenant_name, n: x.n })}</strong>
              <span className="muted small block">{t(`admin.todo_${x.kind}_hint`, { n: x.n })}{x.phone && ` · ${x.phone}`}</span>
            </span>
            <Icon name="chevron" size={18} />
          </Link>
        ))}
      </div>

      <div className="card admin-numbers">
        <span><span className="muted small block">{t('admin.income_month')}</span><strong>{formatDirams(data.income_month)} {t('common.som')}</strong></span>
        <span><span className="muted small block">{t('admin.o_tenants')}</span><strong>{data.tenants}</strong></span>
        <span><span className="muted small block">{t('admin.o_paid')}</span><strong className="tone-income">{data.paid}</strong></span>
        <span><span className="muted small block">{t('admin.o_trial')}</span><strong>{data.trial}</strong></span>
        <span><span className="muted small block">{t('admin.o_signups_7d')}</span><strong>{data.signups_7d}</strong></span>
      </div>

      <h3 className="day-title">{t('admin.recent')}</h3>
      {data.recent.length === 0 && <p className="card muted center-text">{t('admin.no_recent')}</p>}
      {data.recent.length > 0 && (
        <div className="card list">
          {data.recent.map((r) => (
            <Link key={r.id} href={`/admin/tenants?open=${r.id}`} className="list-row todo-row">
              <div className="grow">
                <strong>{r.name}</strong>
                <div className="muted small">{[r.city, r.owner_name, r.phone].filter(Boolean).join(' · ')}</div>
                <div className="muted small">{t('admin.registered', { date: new Date(r.created_at).toLocaleDateString('ru-RU') })}{r.source === 'signup' && ` · ${t('admin.from_site')}`}</div>
              </div>
              <span className={`badge status-${STATUS_TONE[r.status]}`}>{statusText(t, r)}</span>
            </Link>
          ))}
        </div>
      )}

      <details className="card admin-help">
        <summary><strong>{t('admin.how_title')}</strong></summary>
        <ol>
          <li>{t('admin.how_1')}</li>
          <li>{t('admin.how_2')}</li>
          <li>{t('admin.how_3')}</li>
          <li>{t('admin.how_4')}</li>
        </ol>
      </details>
    </section>
  )
}
