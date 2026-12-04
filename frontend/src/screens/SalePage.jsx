// Раздел «Продажа» (касса): разделы меню, плитки блюд (нажатие добавляет в чек, «½» — половина),
// панель «Очистить / Продать · N · сумма», окно «Чек», «Продажи сегодня».
import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { SECTIONS } from '../components/DishSheet'
import { CardSheet, num } from '../components/LoyaltySheets'
import Money from '../components/Money'
import Icon from '../components/Icon'
import ReceiptSheet from '../components/ReceiptSheet'
import SaleDetailSheet, { saleKindLabel } from '../components/SaleDetailSheet'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { usePrint } from '../hooks/usePrint'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatDirams, formatPrice, formatQty } from '../services/format'

const CART_KEY = 'saleCart'
const loadCart = () => {
  try {
    return JSON.parse(sessionStorage.getItem(CART_KEY)) || {}
  } catch {
    return {}
  }
}

export default function SalePage() {
  const { t, localName, lang } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { can, me } = useAuth()
  const { autoPrint, printSale } = usePrint()
  const [dishes, setDishes] = useState(null)
  const [sales, setSales] = useState([])
  const [section, setSection] = useState('popular')
  const [query, setQuery] = useState('')
  const [popular, setPopular] = useState([]) // id блюд: самые продаваемые за 14 дней — первыми
  const [cart, setCart] = useState(loadCart) // { «id:0» | «id:1» (½): количество }
  const [receiptOpen, setReceiptOpen] = useState(false)
  const [openedSale, setOpenedSale] = useState(null)
  const [shortage, setShortage] = useState(null)
  const [gift, setGift] = useState(null) // гость набрал штампы — можно выдать подарок
  const [giftCard, setGiftCard] = useState(null)
  const [error, setError] = useState(null)

  const loadSales = useCallback(() => api.get('/sales').then(setSales).catch(() => {}), [])

  useEffect(() => {
    api.get('/menu/dishes').then(setDishes).catch(setError)
    api.get('/sales/popular').then(setPopular).catch(() => {})
    loadSales()
  }, [loadSales])

  useEffect(() => {
    sessionStorage.setItem(CART_KEY, JSON.stringify(cart))
  }, [cart])

  const byId = Object.fromEntries((dishes ?? []).map((d) => [d.id, d]))
  const lines = Object.entries(cart)
    .map(([key, qty]) => {
      const [id, half] = key.split(':')
      const dish = byId[id]
      if (!dish || qty <= 0) return null
      return { key, dish, half: half === '1', qty, price: half === '1' ? dish.half_price : dish.price }
    })
    .filter(Boolean)
  const count = lines.reduce((s, l) => s + l.qty, 0)
  const total = lines.reduce((s, l) => s + l.qty * l.price, 0)

  // Все блюда убрали из чека кнопкой «−» — окно закрывается
  useEffect(() => {
    if (receiptOpen && count === 0) setReceiptOpen(false)
  }, [receiptOpen, count])

  const add = (key) => setCart((c) => ({ ...c, [key]: (c[key] || 0) + 1 }))
  const setQty = (key, qty) =>
    setCart((c) => {
      const next = { ...c }
      if (qty <= 0) delete next[key]
      else next[key] = qty
      return next
    })

  const onSold = ({ sale, shortage: short, loyalty }) => {
    setReceiptOpen(false)
    setCart({})
    const stamps = loyalty?.added ? ` · ${loyalty.name} +${num(loyalty.added)} ${t('loyalty.stamp_short')}` : ''
    toast(sale.kind === 'staff' ? t('sale.staff_done') : t('sale.sold', { sum: formatDirams(sale.total) }) + stamps)
    setGift(loyalty?.rewards_ready > 0 ? loyalty : null)
    if (autoPrint && sale.kind !== 'staff') printSale(sale)
    setShortage(short.length ? short : null)
    loadSales()
  }

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!dishes) return <p className="muted">{t('common.loading')}</p>

  const usedSections = SECTIONS.filter((s) => dishes.some((d) => d.section === s))
  const rank = new Map(popular.map((id, i) => [id, i]))
  const byPopularity = (a, b) => (rank.get(a.id) ?? 999) - (rank.get(b.id) ?? 999)
  const needle = query.trim().toLowerCase()
  const sectionNow = popular.length === 0 && section === 'popular' ? 'all' : section
  const visible = needle
    ? dishes.filter((d) => `${d.name_ru} ${d.name_tj}`.toLowerCase().includes(needle)).sort(byPopularity)
    : sectionNow === 'popular'
      ? dishes.filter((d) => rank.has(d.id)).sort(byPopularity).slice(0, 12)
      : dishes.filter((d) => sectionNow === 'all' || d.section === sectionNow)

  return (
    <section className={`stack ${count ? 'with-sale-bar' : ''}`}>
      <div className="segmented sale-switch" role="group">
        <span className="seg-link active">{t('tables.cashier')}</span>
        <Link href="/tables" className="seg-link">{t('tables.title')}</Link>
      </div>
      {can('menu') && <Link href="/menu" className="button-link">{t('more.menu')}</Link>}

      {shortage && (
        <div className="note shortage" role="alert">
          <strong>{t('sale.shortage')}</strong>{' '}
          {shortage.map((s) => `${lang === 'tj' ? s.name_tj : s.name_ru} ${formatQty(s.needed - s.written)} ${t(`units.${s.unit}`)}`).join(', ')}
          <button type="button" className="icon-button" aria-label={t('common.close')} onClick={() => setShortage(null)}>×</button>
        </div>
      )}

      {gift && (
        <div className="note gift-note" role="status">
          <span className="grow">🎁 {t('loyalty.sale_gift', { name: gift.name })}</span>
          <button type="button" className="primary" onClick={() => { setGiftCard(gift.card_id); setGift(null) }}>{t('loyalty.redeem_short')}</button>
          <button type="button" className="icon-button" aria-label={t('common.close')} onClick={() => setGift(null)}>×</button>
        </div>
      )}

      {dishes.length === 0 ? (
        <p className="card muted center-text">{t('sale.no_dishes')}</p>
      ) : (
        <>
          <label className="search sale-search">
            <Icon name="search" size={18} />
            <input type="search" value={query} placeholder={t('sale.search')} aria-label={t('sale.search')} onChange={(e) => setQuery(e.target.value)} />
            {query && <button type="button" className="icon-button" aria-label={t('common.close')} onClick={() => setQuery('')}>×</button>}
          </label>
          {!needle && (
            <div className="chips scroll-chips">
              {[...(popular.length ? ['popular'] : []), 'all', ...usedSections].map((s) => (
                <button key={s} type="button" className={`chip ${sectionNow === s ? 'active' : ''}`} aria-pressed={sectionNow === s}
                  onClick={() => setSection(s)}>
                  {s === 'popular' ? `⭐ ${t('sale.popular')}` : s === 'all' ? t('money.all') : t(`sections.${s}`)}
                </button>
              ))}
            </div>
          )}
          {needle && visible.length === 0 && <p className="card muted center-text">{t('sale.not_found')}</p>}
          <div className="tiles">
            {visible.map((d) => {
              const inCart = (cart[`${d.id}:0`] || 0) + (cart[`${d.id}:1`] || 0)
              return (
                <div key={d.id} className={`tile ${inCart ? 'in-cart' : ''}`}>
                  <button type="button" className="tile-main" onClick={() => add(`${d.id}:0`)}>
                    <span className="tile-name">{localName(d)}</span>
                    <span className="num tile-price">{formatPrice(d.price)} {t('common.som')}</span>
                  </button>
                  {d.half_price != null && !d.is_combo && (
                    <button type="button" className="tile-half" onClick={() => add(`${d.id}:1`)}>
                      ½ · {formatPrice(d.half_price)} {t('common.som')}
                    </button>
                  )}
                  {inCart > 0 && (
                    <span className="num tile-count">
                      {cart[`${d.id}:1`] ? `${cart[`${d.id}:0`] || 0}+½` : inCart}
                    </span>
                  )}
                </div>
              )
            })}
          </div>
        </>
      )}

      <div className="stack-tight">
        <h3 className="day-title">{t(can('money.view_all') ? 'sale.today' : 'sale.my_today')}</h3>
        {sales.length === 0 && <p className="card muted center-text">{t('sale.no_sales')}</p>}
        {sales.length > 0 && (
          <div className="card list">
            {sales.map((s) => (
              <button key={s.id} type="button" className="list-row" onClick={() => setOpenedSale(s.id)}>
                <div className="grow">
                  <strong className="ellipsis block">
                    {s.lines.map((l) => `${lang === 'tj' ? l.name_tj : l.name_ru}${l.half ? ' ½' : ''} ×${l.qty}`).join(', ')}
                  </strong>
                  <div className="muted small ellipsis">
                    {new Date(s.created_at).toTimeString().slice(0, 5)} · {saleKindLabel(t, s)}
                    {s.comment && ` · ${s.comment}`}
                  </div>
                </div>
                {s.kind === 'staff'
                  ? <span className="muted small">{t('sale.staff_short')}</span>
                  : <Money dirams={s.total} currency={false} tone={s.kind === 'credit' ? undefined : 'income'} />}
              </button>
            ))}
          </div>
        )}
      </div>

      {count > 0 && (
        <div className="sale-bar">
          <button type="button" onClick={() => setCart({})}>{t('sale.clear')}</button>
          <button type="button" className="primary big grow" onClick={() => setReceiptOpen(true)}>
            {t('sale.sell')} · {count} · <span className="num">{formatDirams(total)} {t('common.som')}</span>
          </button>
        </div>
      )}

      {receiptOpen && (
        <ReceiptSheet lines={lines} onChangeQty={setQty} onClose={() => setReceiptOpen(false)} onSold={onSold} />
      )}
      {giftCard && <CardSheet cardId={giftCard} tenantName={me.tenant.name} onClose={() => setGiftCard(null)} />}
      {openedSale && (
        <SaleDetailSheet saleId={openedSale} onClose={() => setOpenedSale(null)}
          onDeleted={() => { setOpenedSale(null); toast(t('common.deleted')); loadSales() }} />
      )}
    </section>
  )
}
