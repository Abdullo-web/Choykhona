// «Столы → Статистика»: за 7 / 30 дней — сколько счетов, сколько в среднем сидели, выручка по каждому столу.
import { useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import Money from './Money'

const dur = (t, m) => (m < 60 ? t('tables.min', { n: m }) : t('tables.hours', { h: Math.floor(m / 60), m: m % 60 }))

export default function TableStatsTab() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [days, setDays] = useState(7)
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { setData(null); api.get(`/table-stats?days=${days}`).then(setData).catch(setError) }, [days])
  const max = data ? Math.max(1, ...data.tables.map((s) => s.revenue)) : 1
  return (
    <div className="stack">
      <div className="chips">
        {[1, 7, 30].map((d) => <button key={d} type="button" className={`chip ${days === d ? 'active' : ''}`} onClick={() => setDays(d)}>{t(`booking.days_${d}`)}</button>)}
      </div>
      {error && <p className="alert">{errorText(error)}</p>}
      {data && (
        <>
          <div className="grid-2">
            <div className="card stat"><span className="muted small">{t('booking.orders')}</span><span className="num big-num">{data.orders}</span></div>
            <div className="card stat"><span className="muted small">{t('booking.avg_time')}</span><span className="num big-num">{dur(t, data.avg_minutes)}</span></div>
          </div>
          {data.tables.length === 0 ? <p className="card muted center-text">{t('booking.no_stats')}</p> : (
            <div className="card list">
              {data.tables.map((s) => (
                <div key={s.table_id} className="list-row static stat-row">
                  <div className="grow">
                    <strong>{s.table_name}</strong>
                    <div className="muted small">{t('booking.row', { n: s.orders, avg: dur(t, s.avg_minutes) })}</div>
                    <div className="stat-bar"><span style={{ width: `${Math.round((s.revenue / max) * 100)}%` }} /></div>
                  </div>
                  <Money dirams={s.revenue} />
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}
