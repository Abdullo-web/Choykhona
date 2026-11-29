// Раздел «Меню и рецепты» (право «menu»): блюда по разделам, цена, себестоимость и прибыль, пометки.
import { useCallback, useEffect, useState } from 'react'
import DishSheet, { SECTIONS } from '../components/DishSheet'
import Money from '../components/Money'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

function DishRow({ dish, onClick }) {
  const { t, localName } = useI18n()
  const loss = dish.profit != null && dish.profit < 0
  return (
    <button type="button" className={`list-row dish-row ${dish.is_active ? '' : 'dimmed'}`} onClick={onClick}>
      <div className="grow">
        <strong>{localName(dish)}</strong>
        {dish.cost != null && (
          <div className="muted small">{t('menu.cost_line')} <Money dirams={dish.cost} currency={false} /></div>
        )}
        {dish.is_combo && dish.separate_price != null && dish.separate_price > dish.price && (
          <div className="muted small">{t('menu.separate_line')} <Money dirams={dish.separate_price} currency={false} /></div>
        )}
        <div className="tags">
          {!dish.has_recipe && <span className="badge badge-gold">{t(dish.is_combo ? 'menu.no_combo' : 'menu.no_recipe')}</span>}
          {dish.has_recipe && dish.missing_price && <span className="badge badge-gold">{t('menu.no_price')}</span>}
          {loss && <span className="badge badge-low">{t('menu.loss')}</span>}
          {!dish.is_active && <span className="badge badge-muted">{t('stock.hidden')}</span>}
        </div>
      </div>
      <div className="right">
        <span>
          <Money dirams={dish.price} currency={false} />
          {dish.half_price != null && <span className="muted small"> · ½ <Money dirams={dish.half_price} currency={false} /></span>}
        </span>
        {dish.profit != null && (
          <span className={`small strong ${loss ? 'tone-expense' : dish.profit_pct < 25 ? 'tone-gold' : 'tone-income'}`}>
            {dish.profit > 0 ? '+' : ''}<Money dirams={dish.profit} currency={false} /> · {Math.round(dish.profit_pct)}%
          </span>
        )}
      </div>
    </button>
  )
}

export default function MenuPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [dishes, setDishes] = useState(null)
  const [products, setProducts] = useState([])
  const [showHidden, setShowHidden] = useState(false)
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(null) // 'new' | блюдо

  const load = useCallback(() => {
    api.get(`/menu/dishes${showHidden ? '?include_hidden=true' : ''}`).then(setDishes).catch(setError)
  }, [showHidden])

  useEffect(() => {
    load()
  }, [load])

  useEffect(() => {
    api.get('/menu/products').then(setProducts).catch(() => {})
  }, [])

  const onSaved = (text) => {
    setEditing(null)
    toast(t(text))
    load()
  }

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!dishes) return <p className="muted">{t('common.loading')}</p>

  return (
    <section className="stack">
      <p className="muted small">{t('menu.hint')}</p>
      <button type="button" className="primary big" onClick={() => setEditing('new')}>{t('menu.add')}</button>
      <label className="check">
        <input type="checkbox" checked={showHidden} onChange={(e) => setShowHidden(e.target.checked)} />
        {t('menu.show_hidden')}
      </label>
      {dishes.length === 0 && <p className="card muted center-text">{t('menu.empty')}</p>}
      {SECTIONS.filter((s) => dishes.some((d) => d.section === s)).map((section) => (
        <div key={section} className="stack-tight">
          <h3 className="day-title">{t(`sections.${section}`)}</h3>
          <div className="card list">
            {dishes.filter((d) => d.section === section).map((d) => (
              <DishRow key={d.id} dish={d} onClick={() => setEditing(d)} />
            ))}
          </div>
        </div>
      ))}
      {editing && (
        <DishSheet dish={editing === 'new' ? null : editing} products={products} dishes={dishes}
          onClose={() => setEditing(null)} onSaved={onSaved} />
      )}
    </section>
  )
}
