// Окно «Новый товар / Изменить товар»: названия, единица, минимальный остаток, срок хранения, активен/скрыт, удаление.
import { useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { parseQty } from '../services/format'
import Segmented from './Segmented'
import Sheet from './Sheet'

const UNITS = ['kg', 'g', 'l', 'pcs', 'pack', 'box', 'sack']

export default function ProductSheet({ product, onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const isNew = !product
  const [form, setForm] = useState({
    name_ru: product?.name_ru ?? '',
    name_tj: product?.name_tj ?? '',
    unit: product?.unit ?? 'kg',
    min_qty: product?.min_qty ? String(product.min_qty).replace('.', ',') : '',
    shelf_days: product?.shelf_days ?? '',
    is_active: product?.is_active ?? true,
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }))

  const run = async (action, doneText) => {
    setBusy(true)
    setError(null)
    try {
      const result = await action()
      onSaved(typeof doneText === 'function' ? doneText(result) : doneText)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  const save = (e) => {
    e.preventDefault()
    const minQty = form.min_qty === '' ? '0' : parseQty(form.min_qty)
    if (minQty === null) return setError({ code: 'qty_invalid' })
    const body = {
      name_ru: form.name_ru, name_tj: form.name_tj, unit: form.unit, min_qty: minQty,
      shelf_days: form.shelf_days === '' ? null : Number(form.shelf_days),
    }
    if (!isNew) body.is_active = form.is_active
    run(() => (isNew ? api.post('/stock/products', body) : api.patch(`/stock/products/${product.id}`, body)), 'common.saved')
  }

  const remove = () => {
    if (!window.confirm(t('stock.delete_product_confirm'))) return
    run(() => api.del(`/stock/products/${product.id}`),
      (res) => (res?.result === 'hidden' ? 'stock.product_hidden_done' : 'common.deleted'))
  }

  return (
    <Sheet title={t(isNew ? 'stock.new_product' : 'stock.edit_product')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <label className="field">
          {t('categories.name_ru')}
          <input value={form.name_ru} required maxLength={80} onChange={(e) => set('name_ru', e.target.value)} />
        </label>
        <label className="field">
          {t('categories.name_tj')}
          <input value={form.name_tj} required maxLength={80} onChange={(e) => set('name_tj', e.target.value)} />
        </label>
        <div className="field">
          {t('stock.unit')}
          <div className="chips" role="group" aria-label={t('stock.unit')}>
            {UNITS.map((u) => (
              <button key={u} type="button" className={`chip ${form.unit === u ? 'active' : ''}`}
                aria-pressed={form.unit === u} onClick={() => set('unit', u)}>
                {t(`units.${u}`)}
              </button>
            ))}
          </div>
        </div>
        <div className="grid-2">
          <label className="field">
            {t('stock.min_qty')}
            <input inputMode="decimal" value={form.min_qty} onChange={(e) => set('min_qty', e.target.value)} />
            <span className="hint">{t('stock.min_qty_hint')}</span>
          </label>
          <label className="field">
            {t('stock.shelf_days')}
            <input inputMode="numeric" value={form.shelf_days}
              onChange={(e) => set('shelf_days', e.target.value.replace(/\D/g, ''))} />
            <span className="hint">{t('stock.shelf_days_hint')}</span>
          </label>
        </div>
        {!isNew && (
          <Segmented label={t('stock.status')} value={form.is_active ? 'active' : 'hidden'}
            onChange={(v) => set('is_active', v === 'active')} options={[
              { value: 'active', label: t('stock.active') },
              { value: 'hidden', label: t('stock.hidden') },
            ]} />
        )}
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className="primary" disabled={busy}>{t('common.save')}</button>
        </div>
        {!isNew && can('products.delete') && (
          <>
            <button type="button" className="danger" onClick={remove} disabled={busy}>{t('stock.delete_product')}</button>
            <p className="hint center-text">{t('stock.delete_product_hint')}</p>
          </>
        )}
      </form>
    </Sheet>
  )
}
