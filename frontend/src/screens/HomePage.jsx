// Главная — просто: «Сегодня заработали» одной большой цифрой, большие кнопки, «Требует внимания»
// (по строке на проблему: срок, склад, долги), «Где деньги» (свёрнуто) и 5 последних записей.
// Каждый блок — только при наличии права.
import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import Icon from '../components/Icon'
import { MethodBadge } from '../components/MethodPicker'
import Money from '../components/Money'
import MoneySheet from '../components/MoneySheet'
import StockMoveSheet from '../components/StockMoveSheet'
import TransactionSheet from '../components/TransactionSheet'
import { useAuth } from '../hooks/useAuth'
import { useUnread } from '../hooks/useUnread'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatQty, isoDate } from '../services/format'

const RECENT = 5
// «Первые шаги»: что сделать новой чайхане, куда ведёт и какое право нужно, чтобы шаг был виден
const SETUP_STEPS = [
  { key: 'dishes', href: '/menu', need: 'menu' },
  { key: 'stock', href: '/stock', need: 'stock.move' },
  { key: 'staff', href: '/users', need: 'users' },
  { key: 'shift', href: '/money', need: 'money.create' },
  { key: 'sale', href: '/sale', need: 'sales' },
]

function expiryText(t, e) {
  if (e.days_left < 0) return t('home.expired', { n: -e.days_left })
  return t(e.days_left === 0 ? 'home.use_today' : 'home.use_tomorrow')
}

export default function HomePage() {
  const { t, formatDay, localName, lang } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const router = useRouter()
  const { me, can } = useAuth()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [moneyType, setMoneyType] = useState(null) // открыто окно «+ Доход / − Расход»
  const [categories, setCategories] = useState(null)
  const [stockType, setStockType] = useState(null) // открыто окно «Приход / Расход товара»
  const [products, setProducts] = useState(null)
  const helpKey = `helpSeen:${me.user.id}`
  const [helpSeen, setHelpSeen] = useState(() => typeof window === 'undefined' || localStorage.getItem(helpKey) === '1')
  const hideHelp = () => { localStorage.setItem(helpKey, '1'); setHelpSeen(true) }
  const unread = useUnread('/notifications/unread', can('users')) // новое от администратора программы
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
  // «Салом, Шавкат!» — имя под лаймовым маркером
  const greeting = t('home.welcome', { name: '\u0000' }).split('\u0000')
  const shortDate = (iso) => iso.split('-').reverse().slice(0, 2).join('.')
  const [showBalances, setShowBalances] = useState(false)
  const cash = data?.balances?.find((b) => b.method === 'cash')
  const balanceTotal = (data?.balances ?? []).reduce((sum, b) => sum + b.amount, 0)
  const unit = (p) => t(`units.${p.unit}`)
  // «Требует внимания»: по одной строке на каждую проблему — подробности по нажатию, в своём разделе
  const attention = []
  if (data?.expiring?.length) {
    const expired = data.expiring.filter((e) => e.days_left < 0)
    attention.push({ key: 'expiry', href: '/stock', red: expired.length > 0,
      title: t('home.check_expiry_n', { n: data.expiring.length }),
      sub: data.expiring.slice(0, 3).map((e) => `${localName(e)} — ${expiryText(t, e)}`).join(', ') })
  }
  if (data?.low_stock?.length) {
    const low = data.low_stock
    attention.push({ key: 'low', href: '/stock', red: low.some((p) => Number(p.remaining) <= 0),
      title: t('home.low_stock_n', { n: low.length }),
      sub: low.slice(0, 3).map((p) => `${localName(p)} ${formatQty(p.remaining)} ${unit(p)}`).join(', ') + (low.length > 3 ? '…' : '') })
  }
  if (data?.supplier_debt > 0) attention.push({ key: 'sup', href: '/suppliers', red: true, title: t('suppliers.total_debt'),
    right: <Money dirams={data.supplier_debt} tone="expense" currency={false} /> })
  if (data?.guest_debt > 0) attention.push({ key: 'guest', href: '/guests', title: t('guests.total'),
    right: <Money dirams={data.guest_debt} tone="income" currency={false} /> })

  return (
    <section className="stack">
      <div>
        <p className="home-date">{formatDay(new Date())}</p>
        <h1 className="greeting">{greeting[0]}<span className="mark">{me.user.name}</span>{greeting[1]}</h1>
      </div>
      {unread.notices > 0 && (
        <Link href="/notifications" className="note sub-note home-msg" role="status">
          <span className="grow">{t('notif.new')} ({unread.notices})</span>
          <Icon name="chevron" size={18} />
        </Link>
      )}
      {unread.chat > 0 && (
        <Link href="/chat" className="note sub-note home-msg" role="status">
          <span className="grow">{t('chat.new')} ({unread.chat})</span>
          <Icon name="chevron" size={18} />
        </Link>
      )}
      {data?.setup && (() => {
        // «Первые шаги» новой чайханы: галочки ставятся сами, когда шаг сделан
        const steps = SETUP_STEPS.filter((s) => can(s.need))
        const done = steps.filter((s) => data.setup[s.key]).length
        const next = steps.find((s) => !data.setup[s.key])
        return (
          <div className="card list setup-card">
            <div className="setup-head">
              <h2>{t('setup.title')}</h2>
              <span className="muted small">{t('setup.progress', { done, all: steps.length })}</span>
            </div>
            <div className="setup-bar" aria-hidden="true"><span style={{ width: `${(done / steps.length) * 100}%` }} /></div>
            {steps.map((s, i) => {
              const ok = data.setup[s.key]
              return (
                <Link key={s.key} href={s.href} className={`list-row setup-step${ok ? ' done' : ''}${s === next ? ' next' : ''}`}>
                  <span className="setup-check" aria-hidden="true">{ok ? '✓' : i + 1}</span>
                  <span className="grow">
                    <strong>{t(`setup.${s.key}`)}</strong>
                    {!ok && <span className="muted small block">{t(`setup.${s.key}_hint`)}</span>}
                  </span>
                  {!ok && <Icon name="chevron" size={18} />}
                </Link>
              )
            })}
          </div>
        )
      })()}
      {error && <p className="alert">{errorText(error)}</p>}
      {!helpSeen && (
        <div className="note help-note" role="status">
          <span className="grow">👋 {t('help.newcomer')}</span>
          <Link href="/help" className="primary small-btn" onClick={hideHelp}>{t('help.open')}</Link>
          <button type="button" className="icon-button" aria-label={t('common.close')} onClick={hideHelp}>×</button>
        </div>
      )}
      <div className="home-cols">
      <div className="home-main stack">

      {data?.today && (
        <div className="card money-hero">
          <span className="muted">{t(data.today.profit >= 0 ? 'home.earned_today' : 'home.minus_today')}</span>
          <Money dirams={data.today.profit} sign={data.today.profit < 0} tone={data.today.profit < 0 ? 'expense' : undefined} className="money-hero-sum" />
          <div className="money-hero-split">
            <span><span className="muted small block">{t('money.came')}</span><Money dirams={data.today.income} tone="income" currency={false} /></span>
            <span><span className="muted small block">{t('money.went')}</span><Money dirams={data.today.expense} tone="expense" currency={false} /></span>
            {cash && <span><span className="muted small block">{t('methods.balance_cash')}</span><Money dirams={cash.amount} currency={false} /></span>}
          </div>
        </div>
      )}

      {attention.length > 0 && (
        <div className="card list">
          <h2 className="list-title">{t('home.attention')}</h2>
          {attention.map((a) => (
            <Link key={a.key} href={a.href} className="list-row attention-row">
              <span className={`dot ${a.red ? 'dot-red' : 'dot-gold'}`} />
              <span className="grow">
                <strong>{a.title}</strong>
                {a.sub && <span className="muted small block ellipsis">{a.sub}</span>}
              </span>
              {a.right}
              <Icon name="chevron" size={18} />
            </Link>
          ))}
        </div>
      )}

      {data?.balances && (
        <div className="card list">
          <button type="button" className="list-row balances-head" aria-expanded={showBalances} onClick={() => setShowBalances(!showBalances)}>
            <span className="grow">
              <strong>{t('home.where_money')}</strong>
              <span className="muted small block">{t('home.where_money_hint')}</span>
            </span>
            <Money dirams={balanceTotal} currency={false} />
            <span className="day-group-arrow" aria-hidden="true">▾</span>
          </button>
          {showBalances && data.balances.map((b) => (
            <div key={b.method} className="list-row">
              <span className="grow">{t(`methods.balance_${b.method}`)}</span>
              <Money dirams={b.amount} tone={b.amount < 0 ? 'expense' : undefined} currency={false} />
            </div>
          ))}
        </div>
      )}

      </div>
      <div className="home-side stack-tight">
        {can('sales') && (
          <button type="button" className="primary big hero-button" onClick={() => router.push('/sale')}>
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
          <Link href="/assistant" className="assistant-button">
            <Icon name="assistant" size={20} /> {t('home.assistant')}
          </Link>
        )}
      </div>
      </div>

      {data?.recent && (
        <div className="card list">
          <h2 className="list-title">{t(data.recent_is_mine ? 'home.my_today' : 'home.recent')}</h2>
          {data.recent.length === 0 && <p className="muted small list-empty">{t('home.no_records')}</p>}
          {data.recent.slice(0, RECENT).map((item) => {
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
          {(can('money.create') || can('money.view_all')) && data.recent.length > 0 && (
            <Link href="/money" className="list-row all-link">
              <span className="grow">{t('home.all_records')}</span>
              <Icon name="chevron" size={18} />
            </Link>
          )}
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
