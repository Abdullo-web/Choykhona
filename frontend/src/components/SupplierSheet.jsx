// Окно «Новый поставщик / Изменить»: имя, телефон, комментарий.
import { useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import Sheet from './Sheet'

export default function SupplierSheet({ supplier, onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const isNew = !supplier
  const [form, setForm] = useState({
    name: supplier?.name ?? '', phone: supplier?.phone ?? '', comment: supplier?.comment ?? '',
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }))

  const save = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await (isNew ? api.post('/suppliers', form) : api.patch(`/suppliers/${supplier.id}`, form))
      onSaved('common.saved')
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t(isNew ? 'suppliers.new' : 'suppliers.edit')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <label className="field">
          {t('suppliers.name')}
          <input value={form.name} required maxLength={80} placeholder={t('suppliers.name_example')}
            onChange={(e) => set('name', e.target.value)} />
        </label>
        <label className="field">
          {t('suppliers.phone')}
          <input type="tel" value={form.phone} maxLength={30} placeholder="+992 90 000 00 00"
            onChange={(e) => set('phone', e.target.value)} />
        </label>
        <label className="field">
          {t('money.comment')}
          <input value={form.comment} maxLength={200} placeholder={t('suppliers.comment_example')}
            onChange={(e) => set('comment', e.target.value)} />
        </label>
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className="primary" disabled={busy}>{t('common.save')}</button>
        </div>
      </form>
    </Sheet>
  )
}
