// Раздел «Журнал» (право «journal»): вкладки «Действия» (кто, что, когда, с какого IP; галочка
// «Только удаления и изменения») и «Входы».
import { useEffect, useState } from 'react'
import ActionText, { ACTION_ICONS } from '../components/ActionText'
import PeriodFilter, { periodFor } from '../components/PeriodFilter'
import Segmented from '../components/Segmented'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDateTime } from '../services/format'

const RESULT_TONE = { login: 'income', logout: 'muted', wrong_password: 'expense', access_disabled: 'expense', outside_shift: 'expense' }

export default function JournalPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [tab, setTab] = useState('actions')
  const [period, setPeriod] = useState(() => periodFor('today'))
  const [changesOnly, setChangesOnly] = useState(false)
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    setRows(null)
    setError(null)
    const range = `date_from=${period.from}&date_to=${period.to}`
    const url = tab === 'actions' ? `/journal/actions?${range}&changes_only=${changesOnly}` : `/journal/logins?${range}`
    api.get(url).then(setRows).catch(setError)
  }, [tab, period.from, period.to, changesOnly])

  return (
    <section className="stack">
      <Segmented label={t('journal.title')} value={tab} onChange={setTab} options={[
        { value: 'actions', label: t('journal.actions') },
        { value: 'logins', label: t('journal.logins') },
      ]} />
      <PeriodFilter value={period} onChange={setPeriod} />
      {tab === 'actions' && (
        <label className="check">
          <input type="checkbox" checked={changesOnly} onChange={(e) => setChangesOnly(e.target.checked)} />
          {t('journal.changes_only')}
        </label>
      )}
      {error && <p className="alert">{errorText(error)}</p>}
      {!rows && !error && <p className="muted">{t('common.loading')}</p>}
      {rows && rows.length === 0 && <p className="card muted center-text">{t('journal.empty')}</p>}

      {rows && rows.length > 0 && tab === 'actions' && (
        <div className="card list">
          {rows.map((a) => (
            <div key={a.id} className="list-row static action-row">
              <span className={`action-icon ${a.is_change ? 'change' : ''}`} aria-hidden="true">{ACTION_ICONS[a.kind] ?? '•'}</span>
              <div className="grow">
                <div className="action-text"><strong>{a.user_name}</strong> · <ActionText action={a} /></div>
                <div className="muted small">{formatDateTime(a.created_at)}{a.ip && ` · ${a.ip}`}</div>
              </div>
            </div>
          ))}
        </div>
      )}

      {rows && rows.length > 0 && tab === 'logins' && (
        <div className="card list">
          {rows.map((r) => (
            <div key={r.id} className="list-row static">
              <div className="grow">
                <div className="row-between">
                  <strong>{r.user_name || r.login}</strong>
                  <span className={`small strong tone-${RESULT_TONE[r.result]}`}>{t(`journal.results.${r.result}`)}</span>
                </div>
                <div className="muted small">{formatDateTime(r.created_at)} · {r.device} · {r.ip}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
