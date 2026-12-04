// «Склад → Движения»: свёрнуто по дням. Внутри дня:
// «Ушло в блюда · 54 прод.» → продукт за день (Мука 2 кг) → на какие блюда (Самбуса ×6 — 0,75 кг);
// «Казан: Манту · 20 порц.» → что положили; приходы, расходы, списания — как раньше.
import { useState } from 'react'
import { useI18n } from '../hooks/useI18n'
import DayGroup, { Expand } from './DayGroup'
import Icon from './Icon'
import { MoveRow } from './ProductCardSheet'
import { formatQty } from '../services/format'

const time = (iso) => new Date(iso).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })

function ProductUse({ p }) {
  const { t, localName } = useI18n()
  const [open, setOpen] = useState(false)
  const unit = t(`units.${p.unit}`)
  return (
    <div className="use-row">
      <button type="button" className="use-head" aria-expanded={open} onClick={() => setOpen(!open)} disabled={!p.dishes.length}>
        <span className="grow">{localName(p)}</span>
        <span className="num">−{formatQty(p.qty)} {unit}</span>
        {p.dishes.length > 0 && <span className="use-arrow" aria-hidden="true">{open ? '▴' : '▾'}</span>}
      </button>
      {open && (
        <ul className="use-dishes">
          {p.dishes.map((d) => (
            <li key={d.name_ru}>
              <span className="grow">{localName(d)} <span className="muted">×{formatQty(d.portions)}</span></span>
              <span className="num">{formatQty(d.qty)} {unit}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function StockMovesList({ moves, onOpenMove }) {
  const { t, localName } = useI18n()
  const days = new Map()
  const day = (d) => days.get(d) ?? days.set(d, { sales: null, kazans: [], moves: [] }).get(d)
  moves.sales_days.forEach((s) => { day(s.date).sales = s })
  ;(moves.kazans ?? []).forEach((k) => day(k.date).kazans.push(k))
  moves.moves.forEach((m) => day(m.date).moves.push(m))
  const dates = [...days.keys()].sort().reverse()
  const today = new Date()
  const todayIso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`

  return (
    <div className="stack-tight">
      {dates.map((date, i) => {
        const d = days.get(date)
        const parts = []
        if (d.sales) parts.push(t('stock.day_sales', { n: d.sales.sales_count }))
        if (d.kazans.length) parts.push(t('stock.day_kazans', { n: d.kazans.length }))
        const ins = d.moves.filter((m) => m.type === 'in').length
        const outs = d.moves.length - ins
        if (ins) parts.push(t('stock.day_in', { n: ins }))
        if (outs) parts.push(t('stock.day_out', { n: outs }))
        return (
          <DayGroup key={date} date={date} summary={parts.join(' · ')} defaultOpen={date === todayIso || (i === 0 && dates.length <= 2)}>
            {d.sales && (
              <Expand head={<>
                <span className="move-badge move-out"><Icon name="menu" size={18} /></span>
                <div className="grow">
                  <strong>{t('stock.used_in_dishes')}</strong>
                  <div className="muted small">{t('stock.sales_row', { n: d.sales.sales_count })} · {t('stock.products_n', { n: d.sales.products.length })}</div>
                </div>
              </>}>
                <p className="muted small use-hint">{t('stock.use_hint')}</p>
                {d.sales.products.map((p) => <ProductUse key={p.product_id} p={p} />)}
              </Expand>
            )}
            {d.kazans.map((k) => (
              <Expand key={`k${k.id}`} head={<>
                <span className="move-badge move-out"><Icon name="pot" size={18} /></span>
                <div className="grow">
                  <strong>{t('stock.kazan_row', { name: localName({ name_ru: k.dish_ru, name_tj: k.dish_tj }) })}</strong>
                  <div className="muted small">{time(k.created_at)} · {k.author_name} · {k.portions} {t('kazan.portions_short')} · {t('stock.products_n', { n: k.items.length })}</div>
                </div>
              </>}>
                <ul className="use-dishes kazan-list">
                  {k.items.map((it) => (
                    <li key={it.product_id}>
                      <span className="grow">{localName(it)}</span>
                      <span className="num">−{formatQty(it.qty)} {t(`units.${it.unit}`)}</span>
                    </li>
                  ))}
                </ul>
              </Expand>
            ))}
            {d.moves.map((m) => <MoveRow key={m.id} move={m} onClick={() => onOpenMove(m)} />)}
          </DayGroup>
        )
      })}
    </div>
  )
}
