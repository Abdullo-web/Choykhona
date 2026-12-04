// Раздел «Столы»: занятые и свободные столы и топчаны, сумма и время, «Новый заказ» от гостя по QR.
// Нажали на стол — открывается счёт. Настройка столов и печать QR — с правом «Меню».
import Link from 'next/link'
import { useCallback, useEffect, useState } from 'react'
import { QrSvg } from '../components/LoyaltyCard3D'
import Icon from '../components/Icon'
import OrderSheet, { sinceText } from '../components/OrderSheet'
import ReservationsTab from '../components/ReservationsTab'
import Sheet from '../components/Sheet'
import TableStatsTab from '../components/TableStatsTab'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { usePrint } from '../hooks/usePrint'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatDirams } from '../services/format'

const tableUrl = (token) => `${window.location.origin}/t/${token}`

function OpenSheet({ table, onClose, onOpened }) {
  const { t } = useI18n()
  const [guests, setGuests] = useState(null)
  return (
    <Sheet title={table.name} onClose={onClose}>
      <div className="stack">
        <p className="muted">{t('tables.how_many')}</p>
        <div className="guest-count">
          {[1, 2, 3, 4, 5, 6, 8, 10].map((n) => (
            <button key={n} type="button" className={`chip ${guests === n ? 'active' : ''}`} aria-pressed={guests === n} onClick={() => setGuests(n)}>{n}</button>
          ))}
        </div>
        <button type="button" className="primary big" onClick={() => onOpened(guests)}>{t('tables.open')}</button>
      </div>
    </Sheet>
  )
}

function SetupSheet({ tables, onClose, onChanged }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [name, setName] = useState('')
  const [kind, setKind] = useState('table')
  const [error, setError] = useState(null)
  const run = async (request) => {
    setError(null)
    try {
      await request()
      onChanged()
    } catch (err) {
      setError(err)
    }
  }
  return (
    <Sheet title={t('tables.setup')} onClose={onClose}>
      <div className="stack">
        {tables.length === 0 && (
          <button type="button" className="primary" onClick={() => run(() => api.post('/tables/quick-setup', { tables: 10, topchans: 4 }))}>
            {t('tables.quick')}
          </button>
        )}
        <form className="stack-tight" onSubmit={(e) => { e.preventDefault(); if (name.trim()) run(() => api.post('/tables', { name, kind })).then(() => setName('')) }}>
          <div className="grid-2">
            <input value={name} maxLength={40} placeholder={t('tables.name_example')} aria-label={t('tables.name')} onChange={(e) => setName(e.target.value)} />
            <select value={kind} aria-label={t('tables.kind')} onChange={(e) => setKind(e.target.value)}>
              {['table', 'topchan', 'room'].map((k) => <option key={k} value={k}>{t(`tables.kind_${k}`)}</option>)}
            </select>
          </div>
          <button className="dashed">+ {t('tables.add')}</button>
        </form>
        {error && <p className="alert">{errorText(error)}</p>}
        <div className="card list">
          {tables.map((tb) => (
            <div key={tb.id} className={`list-row static ${tb.is_active ? '' : 'dimmed'}`}>
              <div className="grow"><strong>{tb.name}</strong><div className="muted small">{t(`tables.kind_${tb.kind}`)}</div></div>
              <button type="button" className="small-btn" onClick={() => {
                const next = window.prompt(t('tables.rename'), tb.name)
                if (next?.trim()) run(() => api.put(`/tables/${tb.id}`, { name: next, kind: tb.kind, seats: tb.seats, is_active: tb.is_active }))
              }}>{t('tables.rename_short')}</button>
              <button type="button" className="small-btn" onClick={() => run(() => api.put(`/tables/${tb.id}`, { name: tb.name, kind: tb.kind, seats: tb.seats, is_active: !tb.is_active }))}>
                {tb.is_active ? t('tables.hide') : t('tables.show')}
              </button>
              <button type="button" className="icon-button table-delete" aria-label={`${t('tables.delete')}: ${tb.name}`}
                onClick={() => window.confirm(t('tables.delete_confirm', { name: tb.name })) && run(() => api.del(`/tables/${tb.id}`))}>
                <Icon name="trash" size={18} />
              </button>
            </div>
          ))}
        </div>
      </div>
    </Sheet>
  )
}

function QrSheet({ tables, tenantName, onClose }) {
  const { t } = useI18n()
  return (
    <Sheet title={t('tables.qr_title')} onClose={onClose}>
      <div className="stack">
        <p className="hint">{t('tables.qr_hint')}</p>
        <div className="qr-grid" id="poster">
          {tables.filter((tb) => tb.is_active).map((tb) => (
            <div key={tb.id} className="qr-card">
              <span className="qr-tenant">{tenantName}</span>
              <QrSvg value={tableUrl(tb.qr_token)} className="qr-img" />
              <strong>{tb.name}</strong>
              <span className="small">{t('tables.qr_call')}</span>
            </div>
          ))}
        </div>
        <button type="button" className="primary" onClick={() => window.print()}>{t('loyalty.print')}</button>
      </div>
    </Sheet>
  )
}

export default function TablesPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { can, me } = useAuth()
  const { autoPrint, printSale } = usePrint()
  const [tables, setTables] = useState(null)
  const [opening, setOpening] = useState(null)
  const [orderId, setOrderId] = useState(null)
  const [setup, setSetup] = useState(false)
  const [qr, setQr] = useState(false)
  const [tab, setTab] = useState('tables')
  const [error, setError] = useState(null)
  const manage = can('menu')

  const load = useCallback(() => api.get(`/tables${manage ? '?include_hidden=true' : ''}`).then(setTables).catch(setError), [manage])
  useEffect(() => {
    load()
    const timer = setInterval(load, 10000) // новые заказы гостей по QR
    return () => clearInterval(timer)
  }, [load])

  const open = async (table, guests) => {
    try {
      const order = await api.post(`/tables/${table.id}/open`, { guests_count: guests })
      setOpening(null)
      setOrderId(order.id)
      load()
    } catch (err) {
      setError(err)
    }
  }

  if (error && !tables) return <p className="alert">{errorText(error)}</p>
  if (!tables) return <p className="muted">{t('common.loading')}</p>

  const active = tables.filter((tb) => tb.is_active)
  const busy = active.filter((tb) => tb.order)

  return (
    <section className="stack">
      <div className="segmented sale-switch" role="group">
        <Link href="/sale" className="seg-link">{t('tables.cashier')}</Link>
        <span className="seg-link active">{t('tables.title')}</span>
      </div>
      <div className="chips tables-tabs">
        {['tables', 'bookings', 'stats'].map((k) => (
          <button key={k} type="button" className={`chip ${tab === k ? 'active' : ''}`} onClick={() => setTab(k)}>{t(`booking.tab_${k}`)}</button>
        ))}
      </div>
      {tab === 'bookings' && <ReservationsTab tables={active} onSeated={() => { setTab('tables'); load() }} />}
      {tab === 'stats' && <TableStatsTab />}
      {tab === 'tables' && (<>

      {active.length === 0 ? (
        <div className="card stack-tight center-text">
          <p className="muted">{t('tables.none')}</p>
          {manage && <button type="button" className="primary" onClick={() => setSetup(true)}>{t('tables.setup')}</button>}
        </div>
      ) : (
        <>
          <p className="muted small">{t('tables.summary', { busy: busy.length, all: active.length, sum: formatDirams(busy.reduce((s, tb) => s + tb.order.total, 0)) })}</p>
          <div className="table-grid">
            {active.map((tb) => {
              const o = tb.order
              const mins = o ? Math.round((Date.now() - new Date(o.created_at).getTime()) / 60000) : 0
              const age = !o ? '' : mins >= 40 ? 'age-late' : mins >= 20 ? 'age-warn' : 'age-ok'
              const b = tb.next_reservation
              return (
                <button key={tb.id} type="button" className={`table-tile ${o ? 'busy' : ''} ${age} ${o?.pending ? 'pending' : ''} kind-${tb.kind}`}
                  onClick={() => (o ? setOrderId(o.id) : setOpening(tb))}>
                  <span className="table-name">{tb.name}</span>
                  {o ? (
                    <>
                      <span className="num table-sum">{formatDirams(o.total)}</span>
                      <span className="table-meta">{sinceText(t, o.created_at)}{o.guests_count ? ` · ${o.guests_count} 👤` : ''}</span>
                      {o.pending > 0 && <span className="table-new">{t('tables.new_order', { n: o.pending })}</span>}
                    </>
                  ) : <span className="table-meta">{t('tables.free')}</span>}
                  {b && <span className="table-booking">📅 {new Date(b.starts_at).toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })} · {b.name}</span>}
                </button>
              )
            })}
          </div>
        </>
      )}

      {manage && active.length > 0 && (
        <div className="grid-2">
          <button type="button" onClick={() => setSetup(true)}>{t('tables.setup')}</button>
          <button type="button" onClick={() => setQr(true)}>{t('tables.qr_title')}</button>
        </div>
      )}
      {error && <p className="alert">{errorText(error)}</p>}
      </>)}

      {opening && <OpenSheet table={opening} onClose={() => setOpening(null)} onOpened={(g) => open(opening, g)} />}
      {orderId && (
        <OrderSheet orderId={orderId} onClose={() => { setOrderId(null); load() }} onChanged={load}
          onClosed={(result) => {
            setOrderId(null)
            load()
            toast(result ? t('sale.sold', { sum: formatDirams(result.sale.total) }) : t('tables.cancelled'))
            if (result && autoPrint) printSale(result.sale)
          }} />
      )}
      {setup && <SetupSheet tables={tables} onClose={() => setSetup(false)} onChanged={load} />}
      {qr && <QrSheet tables={tables} tenantName={me.tenant.name} onClose={() => setQr(false)} />}
    </section>
  )
}
