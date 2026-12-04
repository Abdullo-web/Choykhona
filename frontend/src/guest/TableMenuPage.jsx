// Меню по QR на столе: гость выбирает блюда и отправляет заказ официанту (официант подтверждает).
// Внизу — что уже заказано за этим столом и сумма. Обновляется само.
import { useCallback, useEffect, useState } from 'react'
import { SECTIONS } from '../components/DishSheet'
import LangSwitch from '../components/LangSwitch'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDirams, formatPrice } from '../services/format'

export default function TableMenuPage({ token }) {
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const [data, setData] = useState(null)
  const [missing, setMissing] = useState(false)
  const [section, setSection] = useState('all')
  const [basket, setBasket] = useState({}) // «id:0» | «id:1» → количество
  const [note, setNote] = useState('')
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const load = useCallback(() => api.get(`/public/tables/${token}`).then(setData).catch((e) => e.status === 404 && setMissing(true)), [token])
  useEffect(() => {
    load()
    const timer = setInterval(() => document.visibilityState === 'visible' && load(), 15000)
    return () => clearInterval(timer)
  }, [load])
  useEffect(() => {
    if (data) document.title = `${data.table_name} · ${data.tenant_name}`
  }, [data])

  if (missing) return <div className="guest-page lc-theme-emerald"><p className="guest-empty">{t('tables.guest_missing')}</p></div>
  if (!data) return <div className="guest-page lc-theme-emerald"><p className="guest-empty">{t('common.loading')}</p></div>

  const name = (d) => (lang === 'tj' ? d.name_tj : d.name_ru)
  const byId = Object.fromEntries(data.menu.map((d) => [d.id, d]))
  const lines = Object.entries(basket).filter(([, q]) => q > 0).map(([key, qty]) => {
    const [id, half] = key.split(':')
    const d = byId[id]
    return { key, d, half: half === '1', qty, price: half === '1' ? d.half_price : d.price }
  })
  const count = lines.reduce((s, l) => s + l.qty, 0)
  const sum = lines.reduce((s, l) => s + l.qty * l.price, 0)
  const change = (key, delta) => setBasket((b) => ({ ...b, [key]: Math.max(0, (b[key] || 0) + delta) }))
  const used = SECTIONS.filter((s) => data.menu.some((d) => d.section === s))
  const visible = data.menu.filter((d) => section === 'all' || d.section === section)

  const send = async () => {
    setBusy(true)
    setError(null)
    try {
      setData(await api.post(`/public/tables/${token}/order`, { lines: lines.map((l) => ({ dish_id: l.d.id, half: l.half, qty: l.qty })), note }))
      setBasket({})
      setNote('')
      setSent(true)
      setTimeout(() => setSent(false), 5000)
    } catch (err) {
      setError(err)
    }
    setBusy(false)
  }

  return (
    <div className="guest-page lc-theme-emerald table-menu">
      <div className="guest-inner">
        <header className="guest-top">
          <span className="guest-tenant">{data.tenant_name}</span>
          <LangSwitch />
        </header>
        <h1 className="guest-h1">{data.table_name} · {t('tables.menu')}</h1>
        {sent && <div className="guest-news" role="status">{t('tables.sent')}</div>}

        <div className="chips scroll-chips guest-chips">
          {['all', ...used].map((s) => (
            <button key={s} type="button" className={`chip ${section === s ? 'active' : ''}`} aria-pressed={section === s}
              onClick={() => setSection(s)}>{s === 'all' ? t('money.all') : t(`sections.${s}`)}</button>
          ))}
        </div>

        <div className="guest-menu">
          {visible.map((d) => (
            <div key={d.id} className="guest-menu-row">
              <div className="grow">
                <strong>{name(d)}</strong>
                <span className="guest-muted">{formatPrice(d.price)} {t('common.som')}{d.half_price != null && ` · ½ ${formatPrice(d.half_price)}`}</span>
              </div>
              {d.half_price != null && (
                <button type="button" className="guest-add half" onClick={() => change(`${d.id}:1`, 1)}>½{basket[`${d.id}:1`] ? ` ×${basket[`${d.id}:1`]}` : ''}</button>
              )}
              <button type="button" className="guest-add" aria-label={`+ ${name(d)}`} onClick={() => change(`${d.id}:0`, 1)}>
                {basket[`${d.id}:0`] ? `×${basket[`${d.id}:0`]}` : '+'}
              </button>
            </div>
          ))}
        </div>

        {data.items.length > 0 && (
          <section className="guest-panel">
            <h2>{t('tables.ordered')}</h2>
            <ul className="guest-history">
              {data.items.map((i, n) => (
                <li key={n}>
                  <span>{name(i)}{i.half ? ' ½' : ''} ×{i.qty}</span>
                  <span className="guest-muted">{i.status === 'pending' ? t('tables.waiting') : t('tables.accepted')}</span>
                </li>
              ))}
            </ul>
            <p><strong>{t('sale.total')}: {formatDirams(data.total)} {t('common.som')}</strong></p>
          </section>
        )}

        {count > 0 && (
          <div className="guest-basket">
            <div className="guest-basket-lines">
              {lines.map((l) => (
                <div key={l.key} className="row-between">
                  <span>{name(l.d)}{l.half ? ' ½' : ''}</span>
                  <span className="guest-qty">
                    <button type="button" aria-label={t('menu.less')} onClick={() => change(l.key, -1)}>−</button>
                    {l.qty}
                    <button type="button" aria-label={t('menu.more')} onClick={() => change(l.key, 1)}>+</button>
                  </span>
                </div>
              ))}
            </div>
            <input value={note} maxLength={120} placeholder={t('tables.note')} aria-label={t('tables.note')} onChange={(e) => setNote(e.target.value)} />
            {error && <p className="guest-error">{errorText(error)}</p>}
            <button type="button" className="guest-button" disabled={busy} onClick={send}>
              {t('tables.send', { n: count, sum: formatDirams(sum) })}
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
