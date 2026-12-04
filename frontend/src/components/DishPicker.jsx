// Окно «Добавить блюда» для счёта стола: разделы меню и плитки (как на кассе), внизу «Добавить · N».
import { useEffect, useState } from 'react'
import { useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatPrice } from '../services/format'
import { SECTIONS } from './DishSheet'
import Sheet from './Sheet'

export default function DishPicker({ title, onClose, onAdd }) {
  const { t, localName } = useI18n()
  const [dishes, setDishes] = useState(null)
  const [section, setSection] = useState('all')
  const [picked, setPicked] = useState({}) // «id:0» | «id:1» → количество
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.get('/menu/dishes').then(setDishes).catch(() => setDishes([]))
  }, [])

  const add = (key) => setPicked((p) => ({ ...p, [key]: (p[key] || 0) + 1 }))
  const count = Object.values(picked).reduce((s, n) => s + n, 0)

  const submit = async () => {
    setBusy(true)
    const lines = Object.entries(picked).map(([key, qty]) => {
      const [id, half] = key.split(':')
      return { dish_id: Number(id), half: half === '1', qty }
    })
    try {
      await onAdd(lines)
    } finally {
      setBusy(false)
    }
  }

  const used = SECTIONS.filter((s) => dishes?.some((d) => d.section === s))
  const visible = (dishes ?? []).filter((d) => section === 'all' || d.section === section)

  return (
    <Sheet title={title} onClose={onClose}>
      <div className="stack">
        {!dishes && <p className="muted">{t('common.loading')}</p>}
        <div className="chips scroll-chips">
          {['all', ...used].map((s) => (
            <button key={s} type="button" className={`chip ${section === s ? 'active' : ''}`} aria-pressed={section === s}
              onClick={() => setSection(s)}>{s === 'all' ? t('money.all') : t(`sections.${s}`)}</button>
          ))}
        </div>
        <div className="tiles">
          {visible.map((d) => {
            const n = (picked[`${d.id}:0`] || 0) + (picked[`${d.id}:1`] || 0)
            return (
              <div key={d.id} className={`tile ${n ? 'in-cart' : ''}`}>
                <button type="button" className="tile-main" onClick={() => add(`${d.id}:0`)}>
                  <span className="tile-name">{localName(d)}</span>
                  <span className="num tile-price">{formatPrice(d.price)} {t('common.som')}</span>
                </button>
                {d.half_price != null && !d.is_combo && (
                  <button type="button" className="tile-half" onClick={() => add(`${d.id}:1`)}>½ · {formatPrice(d.half_price)} {t('common.som')}</button>
                )}
                {n > 0 && <span className="num tile-count">{picked[`${d.id}:1`] ? `${picked[`${d.id}:0`] || 0}+½` : n}</span>}
              </div>
            )
          })}
        </div>
        <div className="grid-2 sticky-actions">
          <button type="button" onClick={() => setPicked({})} disabled={!count}>{t('sale.clear')}</button>
          <button type="button" className="primary" disabled={!count || busy} onClick={submit}>{t('tables.add_n', { n: count })}</button>
        </div>
      </div>
    </Sheet>
  )
}
