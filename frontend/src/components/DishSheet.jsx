// Окно блюда: названия, раздел, цена, «½ порции», рецепт «На 1 порцию» / «На казан» или состав комбо.
// Себестоимость и прибыль считаются сразу, пока вводишь (видны только с правом «цены закупки»).
import { useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDirams, formatQty, parseMoney, parseQty } from '../services/format'
import Icon from './Icon'
import Segmented from './Segmented'
import Sheet from './Sheet'

export const SECTIONS = ['combo', 'plov', 'shashlik', 'soups', 'hot', 'salads', 'bakery', 'tea', 'drinks', 'sweets', 'other']

const toText = (dirams) => (dirams == null ? '' : formatDirams(dirams).replace(/ /g, '').replace(/,00$/, ''))

export default function DishSheet({ dish, products: activeProducts, dishes, onClose, onSaved }) {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const { can } = useAuth()
  const prices = can('stock.prices')
  const isNew = !dish
  const [form, setForm] = useState({
    name_ru: dish?.name_ru ?? '',
    name_tj: dish?.name_tj ?? '',
    section: dish?.section ?? 'plov',
    price: toText(dish?.price),
    half: dish?.half_price != null,
    half_price: toText(dish?.half_price),
    mode: dish?.recipe_mode ?? 'portion',
    portions: dish?.kazan_portions ? String(dish.kazan_portions) : '',
    recipe: (dish?.recipe ?? []).map((r) => ({ product_id: r.product_id, qty: String(r.qty).replace('.', ',') })),
    combo: (dish?.combo ?? []).map((c) => ({ dish_id: c.dish_id, qty: c.qty })),
    to_kitchen: dish?.to_kitchen ?? null, // пусто — по разделу: чай и напитки кухня не готовит
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }))
  const isCombo = form.section === 'combo'
  const kazan = form.mode === 'kazan'
  const portions = Number(form.portions) || 0
  const toKitchen = form.to_kitchen ?? !['tea', 'drinks'].includes(form.section)

  // Скрытые товары и блюда, которые уже есть в рецепте / комбо, тоже показываем — иначе список подменит их.
  const products = [
    ...activeProducts,
    ...(dish?.recipe ?? []).filter((r) => !activeProducts.some((p) => p.id === r.product_id))
      .map((r) => ({ id: r.product_id, name_ru: r.name_ru, name_tj: r.name_tj, unit: r.unit, last_price: null })),
  ]

  // ---- живой расчёт ----
  const productById = Object.fromEntries(products.map((p) => [p.id, p]))
  const rows = form.recipe.map((row) => {
    const product = productById[row.product_id]
    const qty = parseQty(row.qty)
    const per = qty ? (kazan ? (portions ? Number(qty) / portions : null) : Number(qty)) : null
    const cost = per != null && product?.last_price != null ? per * product.last_price : null
    return { ...row, product, per, cost }
  })
  const inCombo = new Set((dish?.combo ?? []).map((c) => c.dish_id))
  const partOptions = [
    ...dishes.filter((d) => !d.is_combo && d.id !== dish?.id && (d.is_active || inCombo.has(d.id))),
    ...(dish?.combo ?? []).filter((c) => !dishes.some((d) => d.id === c.dish_id))
      .map((c) => ({ id: c.dish_id, name_ru: c.name_ru, name_tj: c.name_tj, price: c.price, cost: null })),
  ]
  const partById = Object.fromEntries(partOptions.map((d) => [d.id, d]))
  const comboParts = form.combo.map((c) => ({ ...c, dish: partById[c.dish_id] }))
  const separatePrice = comboParts.reduce((sum, c) => sum + (c.dish?.price ?? 0) * c.qty, 0)

  const price = parseMoney(form.price)
  const cost = isCombo
    ? (comboParts.length && comboParts.every((c) => c.dish?.cost != null) ? comboParts.reduce((s, c) => s + c.dish.cost * c.qty, 0) : null)
    : (rows.length && rows.every((r) => r.cost != null) ? Math.round(rows.reduce((s, r) => s + r.cost, 0)) : null)
  const profit = cost != null && price != null ? price - cost : null

  // ---- изменение строк ----
  const setRow = (i, field, value) => set('recipe', form.recipe.map((r, j) => (j === i ? { ...r, [field]: value } : r)))
  const addRow = () => {
    const used = new Set(form.recipe.map((r) => r.product_id))
    const free = products.find((p) => !used.has(p.id))
    if (free) set('recipe', [...form.recipe, { product_id: free.id, qty: '' }])
  }
  const setPart = (i, field, value) => set('combo', form.combo.map((c, j) => (j === i ? { ...c, [field]: value } : c)))
  const addPart = () => {
    const used = new Set(form.combo.map((c) => c.dish_id))
    const free = partOptions.find((d) => !used.has(d.id))
    if (free) set('combo', [...form.combo, { dish_id: free.id, qty: 1 }])
  }

  const save = async (e) => {
    e.preventDefault()
    if (price === null) return setError({ code: 'amount_invalid' })
    const halfPrice = form.half && !isCombo ? parseMoney(form.half_price) : null
    if (form.half && !isCombo && halfPrice === null) return setError({ code: 'half_price_required' })
    const recipe = []
    if (!isCombo) {
      for (const r of form.recipe) {
        const qty = parseQty(r.qty)
        if (!qty) return setError({ code: 'qty_invalid' })
        recipe.push({ product_id: Number(r.product_id), qty })
      }
      if (kazan && recipe.length && !portions) return setError({ code: 'kazan_portions_required' })
    }
    const body = {
      name_ru: form.name_ru, name_tj: form.name_tj, section: form.section, price, half_price: halfPrice,
      recipe_mode: form.mode, kazan_portions: kazan ? portions || null : null,
      recipe, combo: isCombo ? form.combo.map((c) => ({ dish_id: Number(c.dish_id), qty: c.qty })) : [],
      to_kitchen: isCombo ? null : toKitchen, // комбо: решают блюда внутри него
      is_active: dish?.is_active ?? true,
    }
    setBusy(true)
    setError(null)
    try {
      await (isNew ? api.post('/menu/dishes', body) : api.put(`/menu/dishes/${dish.id}`, body))
      onSaved('common.saved')
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  const remove = async () => {
    if (!window.confirm(t('menu.delete_confirm'))) return
    setBusy(true)
    try {
      const res = await api.del(`/menu/dishes/${dish.id}`)
      onSaved(res?.result === 'hidden' ? 'menu.hidden_done' : 'common.deleted')
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t(isNew ? 'menu.new' : 'menu.edit')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <div className="grid-2">
          <label className="field">
            {t('categories.name_ru')}
            <input value={form.name_ru} required maxLength={80} onChange={(e) => set('name_ru', e.target.value)} />
          </label>
          <label className="field">
            {t('categories.name_tj')}
            <input value={form.name_tj} required maxLength={80} onChange={(e) => set('name_tj', e.target.value)} />
          </label>
          <label className="field">
            {t('menu.section')}
            <select value={form.section} onChange={(e) => set('section', e.target.value)}>
              {SECTIONS.map((s) => <option key={s} value={s}>{t(`sections.${s}`)}</option>)}
            </select>
          </label>
          <label className="field">
            {t('menu.price')}
            <input inputMode="decimal" value={form.price} required onChange={(e) => set('price', e.target.value)} />
          </label>
        </div>

        {!isCombo && (
          <div className="half-row">
            <label className="check grow">
              <input type="checkbox" checked={form.half} onChange={(e) => set('half', e.target.checked)} />
              {t('menu.half_allowed')}
            </label>
            {form.half && (
              <label className="field inline half-price">
                {t('menu.half_price')}
                <input inputMode="decimal" value={form.half_price} onChange={(e) => set('half_price', e.target.value)} />
              </label>
            )}
          </div>
        )}

        {!isCombo && (
          <label className="check">
            <input type="checkbox" checked={toKitchen} onChange={(e) => set('to_kitchen', e.target.checked)} />
            {t('menu.to_kitchen')}
          </label>
        )}

        {!isCombo ? (
          <div className="stack-tight">
            <h3 className="sheet-subtitle">{t('menu.recipe')}</h3>
            <Segmented label={t('menu.recipe')} value={form.mode} onChange={(v) => set('mode', v)} options={[
              { value: 'portion', label: t('menu.per_portion') },
              { value: 'kazan', label: t('menu.per_kazan') },
            ]} />
            <p className="hint">{t(kazan ? 'menu.kazan_hint' : 'menu.portion_hint')}</p>
            {rows.map((row, i) => (
              <div key={i} className="recipe-row">
                <select value={row.product_id} aria-label={t('stock.product')} onChange={(e) => setRow(i, 'product_id', Number(e.target.value))}>
                  {products.map((p) => <option key={p.id} value={p.id}>{localName(p)}</option>)}
                </select>
                <input inputMode="decimal" className="qty-input" aria-label={t('stock.qty')} value={row.qty}
                  placeholder="0,000" onChange={(e) => setRow(i, 'qty', e.target.value)} />
                <span className="unit">{row.product ? t(`units.${row.product.unit}`) : ''}</span>
                <button type="button" className="icon-button" aria-label={t('menu.remove_product')}
                  onClick={() => set('recipe', form.recipe.filter((_, j) => j !== i))}>
                  <Icon name="close" size={18} />
                </button>
                {kazan && row.per != null && row.product && (
                  <span className="per-portion">{t('menu.per_portion_value', { qty: formatQty(row.per), unit: t(`units.${row.product.unit}`) })}</span>
                )}
              </div>
            ))}
            {products.length === 0 && <p className="hint">{t('menu.no_products')}</p>}
            {form.recipe.length < products.length && (
              <button type="button" className="dashed" onClick={addRow}>{t('menu.add_product')}</button>
            )}
            {kazan && (
              <label className="field inline kazan-portions">
                {t('menu.kazan_portions')}
                <input inputMode="numeric" value={form.portions} onChange={(e) => set('portions', e.target.value.replace(/\D/g, ''))} />
              </label>
            )}
          </div>
        ) : (
          <div className="stack-tight">
            <h3 className="sheet-subtitle">{t('menu.combo')}</h3>
            <p className="hint">{t('menu.combo_hint')}</p>
            {comboParts.map((part, i) => (
              <div key={i} className="recipe-row">
                <select value={part.dish_id} aria-label={t('menu.dish')} onChange={(e) => setPart(i, 'dish_id', Number(e.target.value))}>
                  {partOptions.map((d) => <option key={d.id} value={d.id}>{localName(d)}</option>)}
                </select>
                <button type="button" className="step" aria-label={t('menu.less')} onClick={() => setPart(i, 'qty', Math.max(1, part.qty - 1))}>−</button>
                <span className="num step-value">{part.qty}</span>
                <button type="button" className="step" aria-label={t('menu.more')} onClick={() => setPart(i, 'qty', part.qty + 1)}>+</button>
                <button type="button" className="icon-button" aria-label={t('menu.remove_dish')}
                  onClick={() => set('combo', form.combo.filter((_, j) => j !== i))}>
                  <Icon name="close" size={18} />
                </button>
              </div>
            ))}
            {form.combo.length < partOptions.length && (
              <button type="button" className="dashed" onClick={addPart}>{t('menu.add_dish')}</button>
            )}
            {comboParts.length > 0 && price != null && (
              <p className="note good">
                {separatePrice > price
                  ? t('menu.combo_saves', { full: formatDirams(separatePrice), save: formatDirams(separatePrice - price) })
                  : t('menu.combo_full', { full: formatDirams(separatePrice) })}
              </p>
            )}
          </div>
        )}

        {prices && (
          <div className="cost-box">
            <div><span className="muted small">{t('menu.cost')}</span>
              <div className="num">{cost == null ? '—' : `${formatDirams(cost)} ${t('common.som')}`}</div></div>
            <div><span className="muted small">{t('menu.profit')}</span>
              <div className={`num ${profit != null && profit < 0 ? 'tone-expense' : 'tone-income'}`}>
                {profit == null ? '—' : `${formatDirams(profit)}${price ? ` · ${Math.round((profit / price) * 100)}%` : ''}`}
              </div></div>
            {!isCombo && rows.some((r) => r.product && r.product.last_price == null) && <p className="hint span-2">{t('menu.missing_price_hint')}</p>}
          </div>
        )}

        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className="primary" disabled={busy}>{t('common.save')}</button>
        </div>
        {!isNew && (
          <>
            <button type="button" className="danger" onClick={remove} disabled={busy}>{t('menu.delete')}</button>
            <p className="hint center-text">{t('menu.delete_hint')}</p>
          </>
        )}
      </form>
    </Sheet>
  )
}
