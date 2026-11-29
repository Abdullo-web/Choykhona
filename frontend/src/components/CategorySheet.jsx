// Окно категории: тип (только при создании), название RU и TJ, «Скрыть / Показать».
import { useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import Segmented from './Segmented'
import Sheet from './Sheet'

export default function CategorySheet({ category, onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const isNew = !category
  const [form, setForm] = useState({
    type: category?.type ?? 'expense',
    name_ru: category?.name_ru ?? '',
    name_tj: category?.name_tj ?? '',
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }))

  const run = async (action, doneText = 'common.saved') => {
    setBusy(true)
    setError(null)
    try {
      await action()
      onSaved(doneText)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  const save = (e) => {
    e.preventDefault()
    const names = { name_ru: form.name_ru, name_tj: form.name_tj }
    run(() => (isNew ? api.post('/categories', { type: form.type, ...names }) : api.patch(`/categories/${category.id}`, names)))
  }

  const toggleHidden = () =>
    run(() => api.patch(`/categories/${category.id}`, { is_hidden: !category.is_hidden }),
      category.is_hidden ? 'categories.shown' : 'categories.hidden_done')

  return (
    <Sheet title={t(isNew ? 'categories.new' : 'categories.edit')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        {isNew && (
          <Segmented label={t('categories.type')} value={form.type} onChange={(v) => set('type', v)} options={[
            { value: 'income', label: t('categories.income') },
            { value: 'expense', label: t('categories.expense') },
          ]} />
        )}
        <label className="field">
          {t('categories.name_ru')}
          <input value={form.name_ru} required maxLength={80} onChange={(e) => set('name_ru', e.target.value)} />
        </label>
        <label className="field">
          {t('categories.name_tj')}
          <input value={form.name_tj} required maxLength={80} onChange={(e) => set('name_tj', e.target.value)} />
        </label>
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className="primary" disabled={busy}>{t('common.save')}</button>
        </div>
        {!isNew && !category.is_system && (
          <button type="button" onClick={toggleHidden} disabled={busy}>
            {t(category.is_hidden ? 'categories.show' : 'categories.hide')}
          </button>
        )}
      </form>
    </Sheet>
  )
}
