// «Казан»: повар записывает, что реально взял (10 кг мяса, 2 кг риса…) и сколько порций выйдет.
// Калькулятор сразу считает расход на 1 порцию, а у кого есть право «цены» — себестоимость и прибыль.
// «Заложить» — продукты списываются со склада сейчас; продажи этого блюда их больше не списывают.
import { useCallback, useEffect, useMemo, useState } from 'react'
import Icon from '../components/Icon'
import Money from '../components/Money'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useDanger } from '../hooks/useDanger'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatQty, parseQty } from '../services/format'

const time = (iso) => new Date(iso).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
const dayMonth = (iso) => iso.split('-').reverse().slice(0, 2).join('.')

function Calculator({ dish, rows, portions, products, prices }) {
  const { t, localName } = useI18n()
  const lines = rows.map((r) => {
    const p = products[r.product_id]
    const qty = Number(parseQty(r.qty) ?? 0)
    return { ...r, p, qty, per: portions > 0 ? qty / portions : 0, cost: p?.last_price != null ? qty * p.last_price : null }
  }).filter((l) => l.p && l.qty > 0)
  const total = lines.reduce((s, l) => s + (l.cost ?? 0), 0)
  const missing = lines.some((l) => l.cost === null)
  const perPortion = portions > 0 ? Math.round(total / portions) : 0
  const profit = dish ? dish.price - perPortion : 0
  const margin = dish?.price ? Math.round((profit / dish.price) * 100) : 0

  return (
    <div className="card ink-card kazan-calc">
      <h2>{t('kazan.per_portion')}</h2>
      {lines.length === 0 ? <p className="muted small">{t('kazan.calc_empty')}</p> : (
        <ul className="kazan-per">
          {lines.map((l) => (
            <li key={l.key}><span>{localName(l.p)}</span><strong className="num">{formatQty(Math.round(l.per * 1000) / 1000)} {t(`units.${l.p.unit}`)}</strong></li>
          ))}
        </ul>
      )}
      {prices && lines.length > 0 && (
        <div className="kazan-money">
          <div><span className="muted small">{t('kazan.cost_total')}</span><Money dirams={Math.round(total)} /></div>
          <div><span className="muted small">{t('kazan.cost_portion')}</span><Money dirams={perPortion} /></div>
          {dish && <div><span className="muted small">{t('kazan.menu_price')}</span><Money dirams={dish.price} /></div>}
          {dish && <div><span className="muted small">{t('kazan.profit_portion')}</span><span className={profit >= 0 ? '' : 'tone-expense'}><Money dirams={profit} /> · {margin}%</span></div>}
          {missing && <p className="small kazan-warn">{t('kazan.no_price')}</p>}
        </div>
      )}
    </div>
  )
}

function KazanCard({ k, prices, onDelete }) {
  const { t, localName } = useI18n()
  const [open, setOpen] = useState(false)
  const left = Math.max(0, k.portions - k.sold)
  const pct = Math.min(100, Math.round((k.sold / k.portions) * 100))
  return (
    <article className="card kazan-card">
      <button type="button" className="kazan-head" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="kazan-pot"><Icon name="pot" size={20} /></span>
        <span className="grow">
          <strong>{localName({ name_ru: k.dish_ru, name_tj: k.dish_tj })}</strong>
          <span className="muted small block">{dayMonth(k.date)} · {time(k.created_at)} · {k.author_name}</span>
        </span>
        <Icon name="chevron" size={18} />
      </button>
      <div className="kazan-bar" aria-hidden="true"><span style={{ width: `${pct}%` }} /></div>
      <p className="small">{t('kazan.sold_of', { sold: formatQty(k.sold), portions: k.portions })} · <strong>{t('kazan.left', { n: formatQty(left) })}</strong></p>
      {prices && k.cost_per_portion != null && (
        <p className="small muted">{t('kazan.cost_portion')}: <Money dirams={k.cost_per_portion} /> · {t('kazan.menu_price')}: <Money dirams={k.price} /></p>
      )}
      {open && (
        <div className="stack-tight">
          <ul className="kazan-items">
            {k.items.map((i) => (
              <li key={i.product_id}>
                <span>{localName(i)}</span>
                <span className="num">{formatQty(i.qty)} {t(`units.${i.unit}`)}</span>
                <span className="muted small">{t('kazan.per_short', { qty: formatQty(i.per_portion), unit: t(`units.${i.unit}`) })}</span>
              </li>
            ))}
          </ul>
          {k.can_delete && <button type="button" className="danger" onClick={() => onDelete(k)}>{t('kazan.delete')}</button>}
        </div>
      )}
    </article>
  )
}

let keySeq = 0
const row = (product_id = '', qty = '') => ({ key: ++keySeq, product_id, qty })

export default function KazanPage() {
  const confirmDanger = useDanger()
  const { t, localName } = useI18n()
  const { can } = useAuth()
  const errorText = useErrorText()
  const toast = useToast()
  const canCook = can('stock.move')
  const prices = can('stock.prices')
  const [dishes, setDishes] = useState([])
  const [products, setProducts] = useState({})
  const [kazans, setKazans] = useState(null)
  const [dishId, setDishId] = useState('')
  const [portions, setPortions] = useState(10)
  const [rows, setRows] = useState([row()])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [shortage, setShortage] = useState([])

  const loadKazans = useCallback(() => api.get('/kazan').then(setKazans).catch(setError), [])
  useEffect(() => {
    loadKazans()
    if (canCook) {
      api.get('/kazan/dishes').then(setDishes).catch(setError)
      api.get('/stock/products').then((r) => setProducts(Object.fromEntries(r.products.map((p) => [p.id, p])))).catch(setError)
    }
  }, [canCook, loadKazans])

  const dish = useMemo(() => dishes.find((d) => d.id === Number(dishId)), [dishes, dishId])
  const pickDish = (id) => {
    setDishId(id)
    setShortage([])
    const d = dishes.find((x) => x.id === Number(id))
    if (!d) return
    setPortions(d.portions)
    setRows(d.items.length ? d.items.map((i) => row(String(i.product_id), String(i.qty).replace('.', ','))) : [row()])
  }
  const setRow = (key, patch) => setRows(rows.map((r) => (r.key === key ? { ...r, ...patch } : r)))
  const productList = Object.values(products).sort((a, b) => localName(a).localeCompare(localName(b)))
  const ready = dish && portions > 0 && rows.some((r) => r.product_id && parseQty(r.qty))

  const save = async (e) => {
    e.preventDefault()
    if (!ready || busy) return
    const items = rows.filter((r) => r.product_id && parseQty(r.qty)).map((r) => ({ product_id: Number(r.product_id), qty: parseQty(r.qty) }))
    setBusy(true)
    setError(null)
    try {
      const res = await api.post('/kazan', { dish_id: dish.id, portions: Number(portions), items })
      toast(t(res.switched ? 'kazan.done_switched' : 'kazan.done', { name: localName(dish) }))
      setShortage(res.shortage)
      setDishId('')
      setRows([row()])
      loadKazans()
      api.get('/stock/products').then((r) => setProducts(Object.fromEntries(r.products.map((p) => [p.id, p])))).catch(() => {})
      api.get('/kazan/dishes').then(setDishes).catch(() => {})
    } catch (err) { setError(err) }
    setBusy(false)
  }

  const remove = async (k) => {
    const ok = await confirmDanger({
      title: t('kazan.delete_confirm', { name: localName({ name_ru: k.dish_ru, name_tj: k.dish_tj }) }),
      run: (h) => api.del(`/kazan/${k.id}`, h),
    })
    if (!ok) return
    toast(t('common.deleted'))
    loadKazans()
  }

  return (
    <section className="stack">
      {canCook && (
        <form className="card stack-tight" onSubmit={save}>
          <h2>{t('kazan.new')}</h2>
          <p className="muted small">{t('kazan.hint')}</p>
          <label className="field">{t('kazan.dish')}
            <select value={dishId} onChange={(e) => pickDish(e.target.value)}>
              <option value="">{t('kazan.pick_dish')}</option>
              {dishes.map((d) => <option key={d.id} value={d.id}>{localName(d)}</option>)}
            </select>
          </label>

          {dish && (
            <>
              <div className="kazan-rows">
                <span className="small muted">{t('kazan.took')}</span>
                {rows.map((r) => {
                  const p = products[r.product_id]
                  return (
                    <div key={r.key} className="kazan-row">
                      <select value={r.product_id} aria-label={t('kazan.product')} onChange={(e) => setRow(r.key, { product_id: e.target.value })}>
                        <option value="">{t('kazan.product')}…</option>
                        {productList.map((pp) => <option key={pp.id} value={pp.id}>{localName(pp)} ({formatQty(pp.remaining)} {t(`units.${pp.unit}`)})</option>)}
                      </select>
                      <label className="kazan-qty">
                        <input inputMode="decimal" value={r.qty} placeholder="0" aria-label={t('kazan.qty')} onChange={(e) => setRow(r.key, { qty: e.target.value })} />
                        <span>{p ? t(`units.${p.unit}`) : ''}</span>
                      </label>
                      <button type="button" className="icon-button" aria-label={t('common.delete')} onClick={() => setRows(rows.length > 1 ? rows.filter((x) => x.key !== r.key) : [row()])}>
                        <Icon name="close" size={18} />
                      </button>
                    </div>
                  )
                })}
                <button type="button" className="dashed" onClick={() => setRows([...rows, row()])}>+ {t('kazan.add_product')}</button>
              </div>

              <div className="kazan-portions">
                <span className="grow"><strong>{t('kazan.portions')}</strong><span className="muted small block">{t('kazan.portions_hint')}</span></span>
                <button type="button" className="round-btn" aria-label="−" onClick={() => setPortions(Math.max(1, Number(portions) - 1))}>−</button>
                <input inputMode="numeric" value={portions} aria-label={t('kazan.portions')} onChange={(e) => setPortions(e.target.value.replace(/\D/g, '').slice(0, 5))} />
                <button type="button" className="round-btn" aria-label="+" onClick={() => setPortions(Number(portions) + 1)}>+</button>
              </div>

              <Calculator dish={dish} rows={rows} portions={Number(portions)} products={products} prices={prices} />
              <p className="note small">{t('kazan.no_double', { name: localName(dish) })}</p>
            </>
          )}
          {error && <p className="alert" role="alert">{errorText(error)}</p>}
          <button className="primary big" disabled={!ready || busy}>{t('kazan.save')}</button>
        </form>
      )}

      {shortage.length > 0 && (
        <div className="note shortage" role="status">
          <span>{t('kazan.shortage')}: {shortage.map((s) => `${localName(s)} ${formatQty(s.needed - s.written)} ${t(`units.${s.unit}`)}`).join(', ')}</span>
        </div>
      )}

      <h2>{t('kazan.recent')}</h2>
      {kazans === null && !error && <p className="muted">{t('common.loading')}</p>}
      {kazans?.length === 0 && <p className="card muted center-text">{t('kazan.empty')}</p>}
      {kazans?.map((k) => <KazanCard key={k.id} k={k} prices={prices} onDelete={remove} />)}
    </section>
  )
}
