// Раздел «Продажа» (касса): разделы меню, плитки блюд (нажатие добавляет в чек, «½» — половина),
// панель «Очистить / Продать · N · сумма», окно «Чек», «Продажи сегодня».
import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { SECTIONS } from '../components/DishSheet'
import { CardSheet, num } from '../components/LoyaltySheets'
import Money from '../components/Money'
import ReceiptSheet from '../components/ReceiptSheet'
import SaleDetailSheet, { saleKindLabel } from '../components/SaleDetailSheet'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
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
  const [dishes, setDishes] = useState(null)
  const [sales, setSales] = useState([])
  const [section, setSection] = useState('all')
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
    setShortage(short.length ? short : null)
    loadSales()
  }

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!dishes) return <p className="muted">{t('common.loading')}</p>

  const usedSections = SECTIONS.filter((s) => dishes.some((d) => d.section === s))
  const visible = dishes.filter((d) => section === 'all' || d.section === section)

  return (
    <section className={`stack ${count ? 'with-sale-bar' : ''}`}>
      {can('menu') && <Link to="/menu" className="button-link">{t('more.menu')}</Link>}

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
          <div className="chips scroll-chips">
            {['all', ...usedSections].map((s) => (
              <button key={s} type="button" className={`chip ${section === s ? 'active' : ''}`} aria-pressed={section === s}
                onClick={() => setSection(s)}>
                {s === 'all' ? t('money.all') : t(`sections.${s}`)}
              </button>
            ))}
          </div>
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
