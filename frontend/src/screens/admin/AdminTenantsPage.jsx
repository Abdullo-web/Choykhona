// Все чайханы: поиск, фильтр по статусу подписки, карточка чайханы — адрес, телефон, владелец, срок,
// «Записать оплату», «+1 мес. бесплатно», дата, отключить, новый пароль владельцу, история оплат.
import { useCallback, useEffect, useState } from 'react'
import Icon from '../../components/Icon'
import MethodPicker from '../../components/MethodPicker'
import Money from '../../components/Money'
import Sheet from '../../components/Sheet'
import { useErrorText, useI18n } from '../../hooks/useI18n'
import { useToast } from '../../hooks/useToast'
import { api } from '../../services/api'
import { formatDirams, isoDate, parseMoney } from '../../services/format'
import { afterMonths, digits, dmy, paidText, STATUS_TONE, statusText, termText, waLink } from './adminCommon'

// Главные фильтры на виду; редкие — за «Ещё»
const FILTERS = ['all', 'attention', 'paid', 'trial']
const MORE_FILTERS = ['verify', 'soon', 'expired', 'unlimited', 'off']
const IDLE_DAYS = 3 // столько дней без чеков — «может, бросили программу?»
const idleDays = (r) => Math.floor((Date.now() - new Date(r.last_sale_at ?? r.created_at).getTime()) / 86400000)
// «Нужно внимание»: на проверке, подписка кончается или кончилась, давно нет продаж
const needsAttention = (r) => r.is_active && (r.verify_status === 'pending' || r.status === 'soon' || r.status === 'expired'
  || (r.verify_status === 'approved' && idleDays(r) >= IDLE_DAYS))

// Список чайхан в файл для Excel (CSV с разделителем «;» — так его правильно открывает Excel)
function exportCsv(t, rows) {
  const cols = ['name', 'city', 'address', 'owner_name', 'owner_login', 'phone', 'whatsapp', 'status', 'paid_until', 'paid_total', 'sales_30d', 'created_at']
  const head = cols.map((c) => t(`admin.csv_${c}`))
  const value = (r, c) => {
    if (c === 'status') return statusText(t, r)
    if (c === 'paid_total') return (r.paid_total / 100).toFixed(2).replace('.', ',')
    if (c === 'paid_until') return r.paid_until ? dmy(r.paid_until) : ''
    if (c === 'created_at') return new Date(r.created_at).toLocaleDateString('ru-RU')
    return r[c] ?? ''
  }
  const esc = (v) => `"${String(v).replace(/"/g, '""')}"`
  const text = [head, ...rows.map((r) => cols.map((c) => value(r, c)))].map((line) => line.map(esc).join(';')).join('\r\n')
  const url = URL.createObjectURL(new Blob(['\ufeff' + text], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `chaikhany_${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function PaySheet({ row, price, onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [months, setMonths] = useState(1)
  const [amount, setAmount] = useState(price ? formatDirams(price) : '')
  const [method, setMethod] = useState('cash')
  const [comment, setComment] = useState('')
  const [error, setError] = useState(null)
  const pick = (m) => { setMonths(m); if (price) setAmount(formatDirams(price * m)) }
  const save = async (e) => {
    e.preventDefault()
    try {
      onSaved(await api.post(`/platform/tenants/${row.id}/payments`, { months, amount: parseMoney(amount) ?? 0, method, comment }))
    } catch (err) { setError(err) }
  }
  return (
    <Sheet title={t('admin.pay_title', { name: row.name })} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <div className="field">{t('admin.months')}
          <div className="chips">{[1, 3, 6, 12].map((m) => (
            <button key={m} type="button" className={`chip ${months === m ? 'active' : ''}`} aria-pressed={months === m} onClick={() => pick(m)}>{m}</button>
          ))}</div>
        </div>
        <label className="field">{t('money.amount')}<input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
        <MethodPicker value={method} onChange={setMethod} />
        <label className="field">{t('money.comment')}<input value={comment} maxLength={200} onChange={(e) => setComment(e.target.value)} /></label>
        <p className="note good">{t('admin.pay_result', { date: afterMonths(row.paid_until, months) })}</p>
        {error && <p className="alert">{errorText(error)}</p>}
        <button className="primary big">{t('admin.pay_save')}</button>
      </form>
    </Sheet>
  )
}

// Проверка новой чайханы: фото, телефон, WhatsApp, комментарий → «Подтвердить» / «Отклонить»
function VerifyBox({ row, onDone }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [v, setV] = useState(null)
  const [zoom, setZoom] = useState(null)
  const [error, setError] = useState(null)
  useEffect(() => { api.get(`/platform/verification/${row.id}`).then(setV).catch(setError) }, [row.id])
  if (!v) return error ? <p className="alert">{errorText(error)}</p> : null
  const src = (i) => `/api/platform/verification/${row.id}/photos/${i}`
  const act = async (path, body, msg) => {
    try { await api.post(`/platform/verification/${row.id}/${path}`, body); toast(t(msg)); onDone() } catch (err) { setError(err) }
  }
  return (
    <div className={`card stack-tight verify-admin verify-${v.status}`}>
      <h3>{t(`admin.verify_${v.status}`)}</h3>
      {v.sent_at && <p className="muted small">{t('admin.verify_sent', { date: new Date(v.sent_at).toLocaleString('ru-RU') })}</p>}
      {v.photos > 0 ? (
        <div className="verify-photos">
          {Array.from({ length: v.photos }, (_, i) => (
            <button key={i} type="button" className="verify-photo" onClick={() => setZoom(src(i))}><img src={src(i)} alt="" /></button>
          ))}
        </div>
      ) : <p className="muted small">{t('admin.verify_no_photos')}</p>}
      <div className="grid-2">
        {v.phone && <a className="button-link" href={`tel:${digits(v.phone)}`}>📞 {v.phone}</a>}
        {(v.whatsapp || v.phone) && <a className="button-link" href={waLink(v.whatsapp || v.phone)} target="_blank" rel="noreferrer">WhatsApp {v.whatsapp}</a>}
      </div>
      {v.comment && <p className="small">💬 {v.comment}</p>}
      {v.status === 'rejected' && v.note && <p className="small tone-expense">{t('verify.reason')}: {v.note}</p>}
      {error && <p className="alert">{errorText(error)}</p>}
      <div className="grid-2">
        <button type="button" className="danger" onClick={() => { const note = window.prompt(t('admin.verify_reject_prompt')); if (note?.trim()) act('reject', { note }, 'admin.verify_rejected_done') }}>❌ {t('admin.verify_reject')}</button>
        <button type="button" className="primary" onClick={() => window.confirm(t('admin.verify_approve_confirm', { name: row.name })) && act('approve', {}, 'admin.verify_approved_done')}>✅ {t('admin.verify_approve')}</button>
      </div>
      {zoom && <button type="button" className="chat-zoom" onClick={() => setZoom(null)} aria-label={t('common.close')}><img src={zoom} alt="" /></button>}
    </div>
  )
}

function TenantSheet({ row, price, onClose, onChanged, onDeleted }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [info, setInfo] = useState({ name: row.name, city: row.city, address: row.address, phone: row.phone, whatsapp: row.whatsapp, note: row.note })
  const [staff, setStaff] = useState(null)
  const loadStaff = useCallback(() => api.get(`/platform/tenants/${row.id}/staff`).then(setStaff).catch(() => setStaff([])), [row.id])
  useEffect(() => { loadStaff() }, [loadStaff])
  const [date, setDate] = useState(row.paid_until ?? '')
  const [paying, setPaying] = useState(false)
  const [payments, setPayments] = useState([])
  const [error, setError] = useState(null)
  const load = useCallback(() => api.get(`/platform/payments?tenant_id=${row.id}`).then(setPayments).catch(() => {}), [row.id])
  useEffect(() => { load() }, [load])

  const run = async (request, message) => {
    setError(null)
    try {
      const updated = await request()
      if (updated) onChanged(updated)
      toast(t(message))
      load()
    } catch (err) { setError(err) }
  }
  const patch = (body, message = 'common.saved') => run(() => api.patch(`/platform/tenants/${row.id}`, body), message)

  return (
    <Sheet title={row.name} onClose={onClose}>
      <div className="stack">
        <div className="row-between">
          <span className={`badge status-${STATUS_TONE[row.status]}`}>{statusText(t, row)}</span>
          <span className="muted small">{t('admin.registered', { date: new Date(row.created_at).toLocaleDateString('ru-RU') })}{row.source === 'signup' && ` · ${t('admin.from_site')}`}</span>
        </div>
        {row.verify_status !== 'approved' && <VerifyBox row={row} onDone={onClose} />}
        <div className="card stack-tight small">
          <div className="row-between"><span>{t('admin.owner')}</span><strong>{row.owner_name} · @{row.owner_login}</strong></div>
          <div className="row-between"><span>{t('admin.staff')}</span><strong>{row.users}</strong></div>
          <div className="row-between"><span>{t('admin.sales_30d')}</span><strong>{row.sales_30d} · <Money dirams={row.revenue_30d} /></strong></div>
        </div>
        {(row.phone || row.whatsapp) && (
          <div className="grid-2">
            {row.phone ? <a className="button-link" href={`tel:${digits(row.phone)}`}><Icon name="phone" size={18} /> {t('admin.call')}</a> : <span />}
            <a className="button-link" href={waLink(row.whatsapp || row.phone)} target="_blank" rel="noreferrer">WhatsApp</a>
          </div>
        )}

        <h3 className="day-title">{t('admin.subscription')}</h3>
        <div className={`card sub-box term-${STATUS_TONE[row.status]}`}>
          <strong>{statusText(t, row)}</strong>
          <span>{termText(t, row)}</span>
          <span>{paidText(t, row)}</span>
          <span className="hint">{t(`admin.explain_${row.status}`)}</span>
        </div>
        <button type="button" className="primary big" onClick={() => setPaying(true)}>💵 {t('admin.pay')}</button>
        <button type="button" onClick={() => { sessionStorage.setItem('adminOpenChat', String(row.id)); window.location.assign('/admin/messages') }}>💬 {t('admin.write')}</button>
        {!row.is_mine && row.is_active && (
          <button type="button" onClick={() => window.confirm(t('admin.support_confirm', { name: row.name }))
            && run(async () => { await api.post(`/platform/tenants/${row.id}/support-login`, {}); window.location.assign('/') }, 'common.saved')}>
            🛟 {t('admin.support')}
          </button>
        )}
        <button type="button" onClick={() => run(() => api.post(`/platform/tenants/${row.id}/extend`, { months: 1 }), 'admin.gifted')}>🎁 {t('admin.gift')}</button>
        <details className="admin-more">
          <summary>{t('admin.more_actions')}</summary>
          <div className="stack-tight">
            <div className="guest-row">
              <label className="field grow">{t('admin.set_date')}<input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
              <button type="button" disabled={!date} onClick={() => patch({ paid_until: date })}>{t('common.save')}</button>
            </div>
            <button type="button" onClick={() => patch({ no_limit: true })}>{t('admin.make_unlimited')}</button>
            {!row.is_mine && (
              <button type="button" className={row.is_active ? 'danger' : ''} onClick={() => patch({ is_active: !row.is_active })}>
                {t(row.is_active ? 'admin.disable' : 'admin.enable')}
              </button>
            )}
            {!row.is_mine && (
              <button type="button" className="danger" onClick={() => {
                const typed = window.prompt(t('admin.delete_prompt', { name: row.name }))
                if (typed == null) return
                api.post(`/platform/tenants/${row.id}/delete`, { confirm_name: typed })
                  .then(() => { toast(t('admin.deleted')); onDeleted() })
                  .catch(setError)
              }}>🗑 {t('admin.delete')}</button>
            )}
          </div>
        </details>

        <h3 className="day-title">{t('admin.details')}</h3>
        <form className="stack-tight" onSubmit={(e) => { e.preventDefault(); patch(info) }}>
          <label className="field">{t('platform.name')}<input value={info.name} maxLength={120} onChange={(e) => setInfo({ ...info, name: e.target.value })} /></label>
          <div className="grid-2">
            <label className="field">{t('admin.city')}<input value={info.city} maxLength={60} onChange={(e) => setInfo({ ...info, city: e.target.value })} /></label>
            <label className="field">{t('suppliers.phone')}<input type="tel" value={info.phone} maxLength={30} onChange={(e) => setInfo({ ...info, phone: e.target.value.replace(/[^\d+ ()-]/g, '') })} /></label>
          </div>
          <label className="field">{t('admin.address')}<input value={info.address} maxLength={200} onChange={(e) => setInfo({ ...info, address: e.target.value })} /></label>
          <label className="field">WhatsApp<input type="tel" value={info.whatsapp} maxLength={30} placeholder={info.phone} onChange={(e) => setInfo({ ...info, whatsapp: e.target.value.replace(/[^\d+ ()-]/g, '') })} /></label>
          <label className="field">{t('admin.note')}<input value={info.note} maxLength={300} placeholder={t('admin.note_example')} onChange={(e) => setInfo({ ...info, note: e.target.value })} /></label>
          <button>{t('common.save')}</button>
        </form>
        <h3 className="day-title">{t('admin.staff_title')}</h3>
        {staff && (
          <div className="card list">
            {staff.map((u) => (
              <div key={u.id} className={`list-row static ${u.is_active ? '' : 'dimmed'}`}>
                <div className="grow">
                  <strong>{u.name}</strong> <span className="muted small">@{u.login} · {t(`roles.${u.role}`)}</span>
                  <div className="muted small">{u.last_login_at ? t('admin.last_login', { date: new Date(u.last_login_at).toLocaleString('ru-RU').slice(0, 17) }) : t('admin.never_logged')}</div>
                </div>
                <button type="button" className="small-btn" onClick={() => {
                  const password = window.prompt(t('admin.new_password_prompt', { login: u.login }))
                  if (password) run(async () => { setStaff(await api.patch(`/platform/tenants/${row.id}/staff/${u.id}`, { password })) }, 'admin.password_done')
                }}>{t('admin.pw_short')}</button>
                {u.role !== 'owner' && (
                  <button type="button" className="small-btn" onClick={() => run(async () => { setStaff(await api.patch(`/platform/tenants/${row.id}/staff/${u.id}`, { is_active: !u.is_active })) }, 'common.saved')}>
                    {t(u.is_active ? 'admin.user_off' : 'admin.user_on')}
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

        {error && <p className="alert">{errorText(error)}</p>}
        {payments.length > 0 && (
          <div className="card list">
            <h2 className="list-title">{t('admin.payments_history')}</h2>
            {payments.map((p) => (
              <div key={p.id} className="list-row static">
                <div className="grow"><strong>{dmy(p.date)} · {t('admin.months_n', { n: p.months })}</strong>
                  <div className="muted small">{t(`methods.${p.method}`)} · {t('admin.until', { date: dmy(p.paid_until_after) })}{p.comment && ` · ${p.comment}`}</div></div>
                <Money dirams={p.amount} tone="income" currency={false} />
              </div>
            ))}
          </div>
        )}
      </div>
      {paying && <PaySheet row={row} price={price} onClose={() => setPaying(false)} onSaved={(r) => { setPaying(false); onChanged(r); toast(t('admin.paid_done', { date: dmy(r.paid_until) })); load() }} />}
    </Sheet>
  )
}

function NewTenantSheet({ onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const in3 = () => { const d = new Date(); d.setMonth(d.getMonth() + 3); return isoDate(d) }
  const [form, setForm] = useState({ name: '', city: '', address: '', phone: '', owner_name: '', login: '', password: '', paid_until: in3() })
  const [error, setError] = useState(null)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const save = async (e) => {
    e.preventDefault()
    try { onSaved(await api.post('/platform/tenants', form)) } catch (err) { setError(err) }
  }
  return (
    <Sheet title={t('platform.new')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <label className="field">{t('platform.name')}<input value={form.name} required maxLength={120} onChange={set('name')} /></label>
        <div className="grid-2">
          <label className="field">{t('admin.city')}<input value={form.city} maxLength={60} onChange={set('city')} /></label>
          <label className="field">{t('suppliers.phone')}<input type="tel" value={form.phone} maxLength={30} onChange={set('phone')} /></label>
        </div>
        <label className="field">{t('admin.address')}<input value={form.address} maxLength={200} onChange={set('address')} /></label>
        <label className="field">{t('platform.owner_name')}<input value={form.owner_name} required maxLength={80} onChange={set('owner_name')} /></label>
        <div className="grid-2">
          <label className="field">{t('login.login')}<input value={form.login} required autoCapitalize="none" onChange={set('login')} /></label>
          <label className="field">{t('login.password')}<input value={form.password} required minLength={6} onChange={set('password')} /></label>
        </div>
        <label className="field">{t('platform.paid_until')}<input type="date" value={form.paid_until} onChange={set('paid_until')} /></label>
        {error && <p className="alert">{errorText(error)}</p>}
        <button className="primary big">{t('common.save')}</button>
      </form>
    </Sheet>
  )
}

export default function AdminTenantsPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [rows, setRows] = useState(null)
  const [price, setPrice] = useState(0)
  const [filter, setFilter] = useState('all')
  const [moreFilters, setMoreFilters] = useState(false)
  const [q, setQ] = useState('')
  const [opened, setOpened] = useState(null)
  const [creating, setCreating] = useState(false)
  const [error, setError] = useState(null)
  const load = useCallback(() => api.get('/platform/tenants').then((list) => {
    setRows(list)
    // из «Обзора»: /admin/tenants?open=17 — сразу открыть эту чайхану
    const want = Number(new URLSearchParams(window.location.search).get('open'))
    if (want) {
      const row = list.find((r) => r.id === want)
      if (row) setOpened(row)
      window.history.replaceState(null, '', '/admin/tenants')
    }
  }).catch(setError), [])
  useEffect(() => {
    load()
    api.get('/platform/settings').then((s) => setPrice(s.price_month)).catch(() => {})
  }, [load])

  if (error && !rows) return <p className="alert">{errorText(error)}</p>
  if (!rows) return <p className="muted">{t('common.loading')}</p>
  const query = q.trim().toLowerCase()
  const isF = (r, f) => f === 'all' || (f === 'attention' ? needsAttention(r)
    : f === 'verify' ? r.verify_status !== 'approved' : r.status === f)
  const shown = rows.filter((r) => isF(r, filter)
    && (!query || [r.name, r.city, r.address, r.phone, r.owner_name, r.owner_login].join(' ').toLowerCase().includes(query)))
  const count = (f) => rows.filter((r) => isF(r, f)).length

  return (
    <section className="stack">
      <div className="grid-2">
        <button type="button" className="primary" onClick={() => setCreating(true)}>+ {t('platform.new')}</button>
        <button type="button" onClick={() => exportCsv(t, shown)}>⬇ {t('admin.export')}</button>
      </div>
      <label className="search"><Icon name="search" size={18} />
        <input type="search" value={q} placeholder={t('admin.search')} onChange={(e) => setQ(e.target.value)} /></label>
      <div className="chips scroll-chips">
        {[...FILTERS, ...(moreFilters || MORE_FILTERS.includes(filter) ? MORE_FILTERS : [])].map((f) => (
          <button key={f} type="button" className={`chip ${filter === f ? 'active' : ''}`} aria-pressed={filter === f} onClick={() => setFilter(f)}>
            {t(`admin.f_${f}`)} · {count(f)}
          </button>
        ))}
        {!MORE_FILTERS.includes(filter) && (
          <button type="button" className="chip chip-more" aria-expanded={moreFilters} onClick={() => setMoreFilters(!moreFilters)}>
            {t(moreFilters ? 'admin.f_less' : 'admin.f_more')}
          </button>
        )}
      </div>
      {shown.length === 0 && <p className="card muted center-text">{t('admin.none')}</p>}
      <div className="admin-grid">
      {shown.map((r) => (
        <button key={r.id} type="button" className={`card admin-tenant ${r.is_active ? '' : 'dimmed'}`} onClick={() => setOpened(r)}>
          <div className="row-between">
            <strong className="ellipsis">{r.name}{r.is_mine && <span className="muted small"> · {t('platform.mine')}</span>}</strong>
            {r.verify_status !== 'approved'
              ? <span className={`badge verify-badge-${r.verify_status}`}>{t(`admin.vb_${r.verify_status}`)}</span>
              : <span className={`badge status-${STATUS_TONE[r.status]}`}>{statusText(t, r)}</span>}
          </div>
          <div className="muted small ellipsis">{[r.city, r.address].filter(Boolean).join(', ') || t('admin.no_address')}</div>
          <div className="small ellipsis">{r.owner_name} · @{r.owner_login}{r.phone && ` · ${r.phone}`}</div>
          <div className={`admin-term term-${STATUS_TONE[r.status]}`}>{termText(t, r)} · {paidText(t, r)}</div>
          <div className="muted small">{t('admin.line_stats', { n: r.sales_30d, sum: formatDirams(r.revenue_30d), users: r.users })}</div>
          {r.verify_status === 'approved' && (() => {
            const n = idleDays(r)
            if (n >= IDLE_DAYS) return <div className="small idle-warn">⚠️ {t(r.last_sale_at ? 'admin.idle_days' : 'admin.idle_never', { n })}</div>
            return <div className="muted small">{t(n === 0 ? 'admin.last_sale_today' : n === 1 ? 'admin.last_sale_yesterday' : 'admin.last_sale_days', { n })}</div>
          })()}
        </button>
      ))}
      </div>
      {opened && (
        <TenantSheet row={opened} price={price} onClose={() => { setOpened(null); load() }} onDeleted={() => { setOpened(null); load() }}
          onChanged={(r) => { setOpened(r); setRows((all) => all.map((x) => (x.id === r.id ? r : x))) }} />
      )}
      {creating && <NewTenantSheet onClose={() => setCreating(false)} onSaved={() => { setCreating(false); toast(t('common.saved')); load() }} />}
    </section>
  )
}
