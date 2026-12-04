// Раздел «Категории» (право «categories»): доходы и расходы, RU и TJ, скрытые — бледнее.
import { useCallback, useEffect, useState } from 'react'
import CategorySheet from '../components/CategorySheet'
import Icon from '../components/Icon'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

export default function CategoriesPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [list, setList] = useState(null)
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(null) // null | 'new' | категория

  const load = useCallback(() => {
    api.get('/categories?include_hidden=true').then(setList).catch(setError)
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const onSaved = (text) => {
    setEditing(null)
    toast(t(text))
    load()
  }

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!list) return <p className="muted">{t('common.loading')}</p>

  return (
    <section className="stack">
      <button type="button" className="primary big" onClick={() => setEditing('new')}>{t('categories.add')}</button>
      {['income', 'expense'].map((type) => (
        <div key={type} className="stack-tight">
          <h3 className={`day-title tone-${type}`}>{t(type === 'income' ? 'categories.incomes' : 'categories.expenses')}</h3>
          <div className="card list">
            {list.filter((c) => c.type === type).map((c) => (
              <button key={c.id} type="button" className={`list-row ${c.is_hidden ? 'dimmed' : ''}`} onClick={() => setEditing(c)}>
                <div className="grow">
                  <strong>{c.name_ru}</strong>
                  <div className="muted small">{c.name_tj}</div>
                </div>
                {c.is_system && <span className="badge badge-gold">{t('categories.system')}</span>}
                {c.is_hidden && <span className="badge badge-muted">{t('categories.hidden')}</span>}
                <span className="muted"><Icon name="chevron" size={18} /></span>
              </button>
            ))}
          </div>
        </div>
      ))}
      {editing && (
        <CategorySheet category={editing === 'new' ? null : editing} onClose={() => setEditing(null)} onSaved={onSaved} />
      )}
    </section>
  )
}
