// Раздел «Поставщики и долги» (право «suppliers»): общий долг, список, «+ Поставщик», карточка.
import { useCallback, useEffect, useState } from 'react'
import Icon from '../components/Icon'
import Money from '../components/Money'
import SupplierCardSheet from '../components/SupplierCardSheet'
import SupplierDebt from '../components/SupplierDebt'
import SupplierSheet from '../components/SupplierSheet'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

export default function SuppliersPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [showHidden, setShowHidden] = useState(false)
  const [editing, setEditing] = useState(null) // 'new' | поставщик
  const [cardId, setCardId] = useState(null)

  const load = useCallback(() => {
    api.get(`/suppliers${showHidden ? '?include_hidden=true' : ''}`).then(setData).catch(setError)
  }, [showHidden])

  useEffect(() => {
    load()
  }, [load])

  const onSaved = (text) => {
    setEditing(null)
    toast(t(text))
    load()
  }

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!data) return <p className="muted">{t('common.loading')}</p>

  return (
    <section className="stack">
      <div className="card row-between total-card">
        <div>
          <div className="muted small">{t('suppliers.total_debt')}</div>
          <Money dirams={data.total_debt} tone={data.total_debt > 0 ? 'expense' : undefined} className="big-num" />
        </div>
        <button type="button" className="primary" onClick={() => setEditing('new')}>{t('suppliers.add')}</button>
      </div>
      <label className="check">
        <input type="checkbox" checked={showHidden} onChange={(e) => setShowHidden(e.target.checked)} />
        {t('suppliers.show_hidden')}
      </label>

      {data.suppliers.length === 0 && <p className="card muted center-text">{t('suppliers.empty')}</p>}
      {data.suppliers.length > 0 && (
        <div className="card list">
          {data.suppliers.map((s) => (
            <div key={s.id} className={`list-row static ${s.is_active ? '' : 'dimmed'}`}>
              <button type="button" className="row-link grow" onClick={() => setCardId(s.id)}>
                <strong>{s.name}</strong>
                <div className="muted small">
                  {s.last_purchase ? t('suppliers.last_purchase', { date: s.last_purchase.split('-').reverse().join('.') }) : t('suppliers.no_purchases')}
                  {!s.is_active && ` · ${t('stock.hidden')}`}
                </div>
                <SupplierDebt debt={s.debt} className="small strong" />
              </button>
              {s.phone && (
                <a className="call-button" href={`tel:${s.phone.replace(/[^\d+]/g, '')}`} aria-label={`${t('suppliers.call')}: ${s.name}`}>
                  <Icon name="phone" size={20} />
                </a>
              )}
            </div>
          ))}
        </div>
      )}

      {editing && <SupplierSheet supplier={editing === 'new' ? null : editing} onClose={() => setEditing(null)} onSaved={onSaved} />}
      {cardId && !editing && (
        <SupplierCardSheet supplierId={cardId} onClose={() => setCardId(null)}
          onEdit={(s) => setEditing(s)} onChanged={(text) => { toast(t(text)); load() }} />
      )}
    </section>
  )
}
