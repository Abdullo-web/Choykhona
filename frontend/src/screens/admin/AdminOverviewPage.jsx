// Обзор админки: доход от подписок, сколько чайхан на пробе / платят / скоро кончается / просрочено,
// новые регистрации с сайта.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../../hooks/useI18n'
import { api } from '../../services/api'
import { formatDirams } from '../../services/format'
import { STATUS_TONE, statusText } from './adminCommon'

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

  const tiles = [
    ['tenants', data.tenants, ''], ['trial', data.trial, 'tone-trial'], ['paid', data.paid, 'tone-income'],
    ['soon', data.soon, 'tone-warn'], ['expired', data.expired, 'tone-expense'], ['signups_7d', data.signups_7d, ''],
  ]
  return (
    <section className="stack">
      <div className="card stat ink-card">
        <span className="muted small">{t('admin.income_month')}</span>
        <span className="num shift-big">{formatDirams(data.income_month)} {t('common.som')}</span>
        <span className="muted small">{t('admin.income_prev', { sum: formatDirams(data.income_prev_month) })}</span>
      </div>
      <div className="grid-3 admin-tiles">
        {tiles.map(([key, value, tone]) => (
          <div key={key} className="card stat"><span className="muted small">{t(`admin.o_${key}`)}</span><span className={`num big-num ${tone}`}>{value}</span></div>
        ))}
      </div>
      <Link href="/admin/tenants" className="button-link">{t('admin.all_tenants')} →</Link>
      <details className="card admin-help" open={data.tenants === 0}>
        <summary><strong>{t('admin.how_title')}</strong></summary>
        <ol>
          <li>{t('admin.how_1')}</li>
          <li>{t('admin.how_2')}</li>
          <li>{t('admin.how_3')}</li>
          <li>{t('admin.how_4')}</li>
        </ol>
      </details>
      <h3 className="day-title">{t('admin.recent')}</h3>
      {data.recent.length === 0 && <p className="card muted center-text">{t('admin.no_recent')}</p>}
      {data.recent.length > 0 && (
        <div className="card list">
          {data.recent.map((r) => (
            <div key={r.id} className="list-row static">
              <div className="grow">
                <strong>{r.name}</strong>
                <div className="muted small">{[r.city, r.owner_name, r.phone].filter(Boolean).join(' · ')}</div>
                <div className="muted small">{t('admin.registered', { date: new Date(r.created_at).toLocaleDateString('ru-RU') })}{r.source === 'signup' && ` · ${t('admin.from_site')}`}</div>
              </div>
              <span className={`badge status-${STATUS_TONE[r.status]}`}>{statusText(t, r)}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
