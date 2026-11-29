// Главная: итоги дня, балансы, долги, большие кнопки, «Проверьте срок», «Заканчивается на складе»,
// «Последние операции» / «Мои записи за сегодня». Каждый блок — только при наличии права.
import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import Icon from '../components/Icon'
import { MethodBadge } from '../components/MethodPicker'
import Money from '../components/Money'
import MoneySheet from '../components/MoneySheet'
import StockMoveSheet from '../components/StockMoveSheet'
import TransactionSheet from '../components/TransactionSheet'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatQty, isoDate } from '../services/format'

function expiryText(t, e) {
  if (e.days_left < 0) return t('home.expired', { n: -e.days_left })
  return t(e.days_left === 0 ? 'home.use_today' : 'home.use_tomorrow')
}

export default function HomePage() {
  const { t, formatDay, localName, lang } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const navigate = useNavigate()
  const { me, can } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [moneyType, setMoneyType] = useState(null) // открыто окно «+ Доход / − Расход»
  const [categories, setCategories] = useState(null)
  const [stockType, setStockType] = useState(null) // открыто окно «Приход / Расход товара»
  const [products, setProducts] = useState(null)
  const [opened, setOpened] = useState(null)

  const load = useCallback(() => {
    api.get('/home').then(setData).catch(setError)
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const openMoney = async (type) => {
    if (!categories) setCategories(await api.get('/categories'))
    setMoneyType(type)
  }
  const openStock = async (type) => {
    if (!products) setProducts((await api.get('/stock/products')).products)
    setStockType(type)
  }
  const afterChange = (text) => {
    setMoneyType(null)
    setStockType(null)
    setOpened(null)
    setProducts(null)
    toast(t(text))
    load()
  }

  const showAssistant = can('stock.move') || can('reports') || can('stock.prices')
  const shortDate = (iso) => iso.split('-').reverse().slice(0, 2).join('.')

  return (
    <section className="stack">
      <div>
        <h1 className="greeting">{t('home.welcome', { name: me.user.name })}</h1>
        <p className="muted">{t('home.today', { date: formatDay(new Date()) })}</p>
      </div>
      {error && <p className="alert">{errorText(error)}</p>}

      {data?.today && (
        <div className="grid-3 day-totals">
          <div className="card stat"><span className="muted small">{t('home.income')}</span>
            <Money dirams={data.today.income} tone="income" currency={false} /></div>
          <div className="card stat"><span className="muted small">{t('home.expense')}</span>
            <Money dirams={data.today.expense} tone="expense" currency={false} /></div>
          <div className="card stat profit"><span className="muted small">{t('home.profit')}</span>
            <Money dirams={data.today.profit} tone={data.today.profit < 0 ? 'expense' : undefined} currency={false} /></div>
        </div>
      )}

      {data?.balances && (
        <div className="card">
          <h2>{t('money.balances')}</h2>
          <div className="balance-list">
            {data.balances.map((b) => (
              <div key={b.method} className="row-between">
                <span>{t(`methods.balance_${b.method}`)}</span>
                <Money dirams={b.amount} tone={b.amount < 0 ? 'expense' : undefined} />
              </div>
            ))}
          </div>
        </div>
      )}

      {(data?.supplier_debt != null || data?.guest_debt != null) && (
        <div className="grid-2">
          {data.supplier_debt != null && (
            <Link to="/suppliers" className="card stat debt-card">
              <span className="muted small">{t('suppliers.total_debt')}</span>
              <Money dirams={data.supplier_debt} tone={data.supplier_debt > 0 ? 'expense' : undefined} currency={false} />
            </Link>
          )}
          {data.guest_debt != null && (
            <Link to="/guests" className="card stat debt-card">
              <span className="muted small">{t('guests.total')}</span>
              <Money dirams={data.guest_debt} tone={data.guest_debt > 0 ? 'income' : undefined} currency={false} />
            </Link>
          )}
        </div>
      )}

      <div className="stack-tight">
        {can('sales') && (
          <button type="button" className="primary big hero-button" onClick={() => navigate('/sale')}>
            <Icon name="plus" /> {t('home.new_sale')}
          </button>
        )}
        {can('money.create') && (
          <div className="grid-2">
            <button type="button" className="outline-income" onClick={() => openMoney('income')}>+ {t('money.income')}</button>
            <button type="button" className="outline-expense" onClick={() => openMoney('expense')}>− {t('money.expense')}</button>
          </div>
        )}
        {can('stock.move') && (
          <div className="grid-2">
            <button type="button" onClick={() => openStock('in')}>{t('stock.title_in')}</button>
            <button type="button" onClick={() => openStock('out')}>{t('stock.title_out')}</button>
          </div>
        )}
        {showAssistant && (
          <Link to="/assistant" className="assistant-button">
            <Icon name="assistant" size={20} /> {t('home.assistant')}
          </Link>
        )}
      </div>

      {data?.expiring?.length > 0 && (
        <div className="card stack-tight">
          <h2>{t('home.check_expiry')}</h2>
          {data.expiring.map((e, i) => (
            <div key={`${e.product_id}-${i}`} className="expiry-row">
              <span className={`dot ${e.days_left < 0 ? 'dot-red' : 'dot-gold'}`} />
              <div className="grow">
                <strong>{localName(e)} · {formatQty(e.qty_left)} {t(`units.${e.unit}`)}</strong>
                <div className={`small ${e.days_left < 0 ? 'tone-expense strong' : 'muted'}`}>
                  {t('home.bought_ago', { n: e.bought_days_ago })} · {expiryText(t, e)}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {data?.low_stock?.length > 0 && (
        <div className="card stack-tight">
          <h2>{t('home.low_stock')}</h2>
          {data.low_stock.map((p) => (
            <Link key={p.id} to="/stock" className="row-between plain-link">
              <span>{localName(p)}</span>
              <span>
                <span className="num tone-expense">{formatQty(p.remaining)} {t(`units.${p.unit}`)}</span>{' '}
                <span className="muted small">min {formatQty(p.min_qty)} {t(`units.${p.unit}`)}</span>
              </span>
            </Link>
          ))}
        </div>
      )}

      {data?.recent && (
        <div className="card list">
          <h2 className="list-title">{t(data.recent_is_mine ? 'home.my_today' : 'home.recent')}</h2>
          {data.recent.length === 0 && <p className="muted small list-empty">{t('home.no_records')}</p>}
          {data.recent.map((item) => {
            const income = item.type === 'income'
            return (
              <button key={item.id} type="button" className="list-row" onClick={() => setOpened(item)}>
                <div className="grow">
                  <strong className="ellipsis block">{lang === 'tj' ? item.category_tj : item.category_ru}</strong>
                  <div className="muted small ellipsis">
                    {shortDate(item.date)} {new Date(item.created_at).toTimeString().slice(0, 5)} · {item.author_name}
                    {item.comment && ` · ${item.comment}`}
                  </div>
                </div>
                <MethodBadge method={item.method} />
                <Money dirams={income ? item.amount : -item.amount} sign tone={income ? 'income' : 'expense'} currency={false} />
              </button>
            )
          })}
        </div>
      )}

      {moneyType && categories && (
        <MoneySheet type={moneyType} categories={categories} today={isoDate(new Date())}
          onClose={() => setMoneyType(null)} onSaved={() => afterChange('common.saved')} />
      )}
      {stockType && products && (
        <StockMoveSheet type={stockType} products={products} today={isoDate(new Date())}
          onClose={() => setStockType(null)} onSaved={() => afterChange('common.saved')} />
      )}
      {opened && <TransactionSheet item={opened} onClose={() => setOpened(null)} onDeleted={() => afterChange('common.deleted')} />}
    </section>
  )
}
