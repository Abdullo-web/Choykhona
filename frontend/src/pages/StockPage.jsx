// Раздел «Склад»: вкладки «Остатки» и «Движения», кнопки Приход / Расход / Списание, поиск, «+ Товар».
import { useCallback, useEffect, useState } from 'react'
import Icon from '../components/Icon'
import Money from '../components/Money'
import MoveSheet from '../components/MoveSheet'
import PeriodFilter, { periodFor } from '../components/PeriodFilter'
import ProductCardSheet, { MoveRow } from '../components/ProductCardSheet'
import ProductSheet from '../components/ProductSheet'
import Segmented from '../components/Segmented'
import StockMoveSheet from '../components/StockMoveSheet'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatQty, isoDate } from '../services/format'

export default function StockPage() {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { can } = useAuth()
  const canEdit = can('products.edit')
  const [tab, setTab] = useState('stock')
  const [overview, setOverview] = useState(null)
  const [showHidden, setShowHidden] = useState(false)
  const [search, setSearch] = useState('')
  const [period, setPeriod] = useState(() => periodFor('today'))
  const [moveType, setMoveType] = useState('all')
  const [moves, setMoves] = useState(null)
  const [error, setError] = useState(null)
  // Открытые окна
  const [moveSheet, setMoveSheet] = useState(null) // { type, productId }
  const [productSheet, setProductSheet] = useState(null) // 'new' | товар
  const [cardId, setCardId] = useState(null)
  const [openedMove, setOpenedMove] = useState(null)
  const [openDay, setOpenDay] = useState(null) // раскрытая строка «Продажа блюд»

  const loadOverview = useCallback(() => {
    api.get(`/stock/products${showHidden && canEdit ? '?include_hidden=true' : ''}`).then(setOverview).catch(setError)
  }, [showHidden, canEdit])

  const loadMoves = useCallback(() => {
    const typeParam = moveType === 'all' ? '' : `&type=${moveType}`
    api.get(`/stock/moves?date_from=${period.from}&date_to=${period.to}${typeParam}`).then(setMoves).catch(setError)
  }, [period.from, period.to, moveType])

  useEffect(() => {
    loadOverview()
  }, [loadOverview])

  useEffect(() => {
    if (tab === 'moves') loadMoves()
  }, [tab, loadMoves])

  const afterChange = (text) => {
    setMoveSheet(null)
    setProductSheet(null)
    setCardId(null)
    setOpenedMove(null)
    toast(t(text))
    loadOverview()
    if (tab === 'moves') loadMoves()
  }

  const query = search.trim().toLowerCase()
  const products = (overview?.products ?? []).filter(
    (p) => !query || p.name_ru.toLowerCase().includes(query) || p.name_tj.toLowerCase().includes(query),
  )

  return (
    <section className="stack">
      {overview?.stock_value != null && (
        <div className="card row-between">
          <span className="muted">{t('stock.stock_value')}</span>
          <Money dirams={overview.stock_value} className="stat-num" />
        </div>
      )}

      <Segmented label={t('nav.stock')} value={tab} onChange={setTab} options={[
        { value: 'stock', label: t('stock.tab_stock') },
        { value: 'moves', label: t('stock.tab_moves') },
      ]} />

      {can('stock.move') && (
        <div className="grid-3">
          {['in', 'out', 'writeoff'].map((type) => (
            <button key={type} type="button" className={`move-button move-${type}-outline`}
              disabled={!overview?.products.length} onClick={() => setMoveSheet({ type })}>
              {t(`stock.btn_${type}`)}
            </button>
          ))}
        </div>
      )}

      {error && <p className="alert">{errorText(error)}</p>}

      {tab === 'stock' && (
        <>
          <div className="search-row">
            <label className="search">
              <Icon name="search" size={18} />
              <input type="search" placeholder={t('stock.search')} aria-label={t('stock.search')}
                value={search} onChange={(e) => setSearch(e.target.value)} />
            </label>
            {can('products.create') && (
              <button type="button" className="primary" onClick={() => setProductSheet('new')}>{t('stock.add_product')}</button>
            )}
          </div>
          {canEdit && (
            <label className="check">
              <input type="checkbox" checked={showHidden} onChange={(e) => setShowHidden(e.target.checked)} />
              {t('stock.show_hidden')}
            </label>
          )}
          {!overview && <p className="muted">{t('common.loading')}</p>}
          {overview && products.length === 0 && (
            <p className="card muted center-text">{t(query ? 'stock.not_found' : 'stock.empty')}</p>
          )}
          {products.length > 0 && (
            <div className="card list">
              {products.map((p) => (
                <button key={p.id} type="button" className={`list-row ${p.is_active ? '' : 'dimmed'}`} onClick={() => setCardId(p.id)}>
                  <div className="grow">
                    <strong>{localName(p)}</strong>
                    <div className="muted small">
                      {p.last_price !== null ? <><Money dirams={p.last_price} /> / {t(`units.${p.unit}`)}</> : t(`units.${p.unit}`)}
                      {!p.is_active && ` · ${t('stock.hidden')}`}
                    </div>
                  </div>
                  {p.low && <span className="badge badge-low">{t('stock.low')}</span>}
                  <span className={`num ${p.low ? 'tone-expense' : ''}`}>{formatQty(p.remaining)} {t(`units.${p.unit}`)}</span>
                </button>
              ))}
            </div>
          )}
        </>
      )}

      {tab === 'moves' && (
        <>
          <PeriodFilter value={period} onChange={setPeriod} />
          <div className="chips">
            {['all', 'in', 'out', 'writeoff', 'sale'].map((type) => (
              <button key={type} type="button" className={`chip ${moveType === type ? 'active' : ''}`}
                aria-pressed={moveType === type} onClick={() => setMoveType(type)}>
                {t(`stock.filter_${type}`)}
              </button>
            ))}
          </div>
          {!moves && <p className="muted">{t('common.loading')}</p>}
          {moves && moves.moves.length + moves.sales_days.length === 0 && (
            <p className="card muted center-text">{t('stock.no_moves_period')}</p>
          )}
          {moves && moves.moves.length + moves.sales_days.length > 0 && (
            <div className="card list">
              {moves.sales_days.map((day) => (
                <div key={day.date} className="sales-day">
                  <button type="button" className="list-row" aria-expanded={openDay === day.date}
                    onClick={() => setOpenDay(openDay === day.date ? null : day.date)}>
                    <span className="move-badge move-out"><Icon name="menu" size={18} /></span>
                    <div className="grow">
                      <strong>{t('stock.sales_row', { n: day.sales_count })}</strong>
                      <div className="muted small">{day.date.split('-').reverse().slice(0, 2).join('.')} · {t('stock.by_recipes')}</div>
                    </div>
                    <span className="muted">{openDay === day.date ? '▴' : '▾'}</span>
                  </button>
                  {openDay === day.date && (
                    <div className="sales-day-products">
                      {day.products.map((p) => (
                        <div key={p.product_id} className="row-between small">
                          <span>{localName(p)}</span>
                          <span className="num">−{formatQty(p.qty)} {t(`units.${p.unit}`)}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {moves.moves.map((m) => <MoveRow key={m.id} move={m} onClick={() => setOpenedMove(m)} />)}
            </div>
          )}
        </>
      )}

      {moveSheet && (
        <StockMoveSheet type={moveSheet.type} products={overview.products} today={isoDate(new Date())}
          initialProductId={moveSheet.productId} onClose={() => setMoveSheet(null)} onSaved={() => afterChange('common.saved')} />
      )}
      {productSheet && (
        <ProductSheet product={productSheet === 'new' ? null : productSheet} onClose={() => setProductSheet(null)} onSaved={afterChange} />
      )}
      {cardId && !productSheet && !moveSheet && (
        <ProductCardSheet productId={cardId} onClose={() => setCardId(null)}
          onEdit={(p) => setProductSheet(p)} onMove={(id) => setMoveSheet({ type: 'in', productId: id })} />
      )}
      {openedMove && <MoveSheet move={openedMove} onClose={() => setOpenedMove(null)} onDeleted={() => afterChange('common.deleted')} />}
    </section>
  )
}
