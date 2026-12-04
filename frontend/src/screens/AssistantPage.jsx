// Раздел «Помощник»: «Купить на завтра» (с кнопкой «Скопировать список») и советы «Как заработать больше».
import { useEffect, useState } from 'react'
import Icon from '../components/Icon'
import Money from '../components/Money'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'
import { formatPrice, formatQty } from '../services/format'

// Значок и цвет совета
const TIP_STYLE = {
  raise_price: ['trend', 'blue'], loss: ['alert', 'red'], offer_more: ['star', 'green'], not_sold: ['info', 'gold'],
  no_recipe: ['info', 'gold'], most_spoiled: ['alert', 'red'], peak_hour: ['clock', 'blue'], quiet_hours: ['clock', 'gold'],
  no_purchase_price: ['info', 'gold'], cheaper: ['money', 'green'], expiring: ['alert', 'red'],
  guests_owe: ['money', 'blue'], supplier_debts: ['money', 'red'],
}

// Копирование работает и без HTTPS (по Wi-Fi), через запасной способ
async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    const area = document.createElement('textarea')
    area.value = text
    document.body.appendChild(area)
    area.select()
    const ok = document.execCommand('copy')
    area.remove()
    return ok
  }
}

function TipText({ tip }) {
  const { t, localName } = useI18n()
  const d = tip.data
  const unit = (u) => t(`units.${u}`)
  const list = (items, render) => items.map((x, i) => <div key={i}>{render(x)}</div>)
  switch (tip.kind) {
    case 'raise_price':
      return list(d.dishes, (x) => t('assistant.raise_price', { name: localName(x), pct: x.pct, price: formatPrice(x.suggested) }))
    case 'loss':
      return list(d.dishes, (x) => <>{t('assistant.loss', { name: localName(x), price: formatPrice(x.price) })} <Money dirams={x.cost} /></>)
    case 'offer_more':
      return list(d.dishes, (x) => t('assistant.offer_more', { name: localName(x), pct: x.pct, n: x.sold }))
    case 'not_sold':
      return t('assistant.not_sold', { names: d.dishes.map(localName).join(', ') })
    case 'no_recipe':
      return t('assistant.no_recipe', { names: d.dishes.map(localName).join(', ') })
    case 'most_spoiled':
      return t('assistant.most_spoiled', { name: localName(d), qty: formatQty(d.qty), unit: unit(d.unit) })
    case 'peak_hour':
      return t('assistant.peak_hour', { hour: d.hour, n: d.checks })
    case 'quiet_hours':
      return t('assistant.quiet_hours', { from: d.from, to: d.to })
    case 'no_purchase_price':
      return t('assistant.no_purchase_price', { names: d.products.map(localName).join(', ') })
    case 'cheaper':
      return list(d.items, (x) => (
        <>{localName(x)}: {x.cheap} — <Money dirams={x.cheap_price} currency={false} />, {x.dear} — <Money dirams={x.dear_price} currency={false} /> {t('assistant.per_unit', { unit: unit(x.unit), pct: x.pct })}</>
      ))
    case 'expiring':
      return <>{d.items.map((x) => `${localName(x)} ${formatQty(x.qty_left)} ${unit(x.unit)}`).join(', ')} — {t('assistant.expiring')}</>
    case 'guests_owe':
      return <>{t('assistant.total')} <Money dirams={d.total} /> {t('assistant.most_guest', { name: d.name })} <Money dirams={d.debt} />
        {d.since && ` ${t('assistant.since', { date: d.since.split('-').reverse().join('.') })}`}</>
    case 'supplier_debts':
      return <>{t('assistant.total')} <Money dirams={d.total} /> {t('assistant.most_supplier', { name: d.name })} <Money dirams={d.debt} /></>
    default:
      return null
  }
}

export default function AssistantPage() {
  const { t, localName, formatDay } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    api.get('/assistant').then(setData).catch(setError)
  }, [])

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!data) return <p className="muted">{t('common.loading')}</p>

  const { plan, tips } = data
  const tomorrow = new Date(`${plan.tomorrow}T12:00:00`)
  const tomorrowText = `${formatDay(tomorrow).split(',')[0]}, ${plan.tomorrow.split('-').reverse().slice(0, 2).join('.')}`

  const copy = async () => {
    const lines = plan.rows.map((r) => `• ${localName(r)} — ${formatQty(r.buy)} ${t(`units.${r.unit}`)}`)
    const ok = await copyText(`${t('assistant.buy_title', { day: tomorrowText })}\n${lines.join('\n')}`)
    toast(t(ok ? 'assistant.copied' : 'errors.error'))
  }

  return (
    <section className="stack">
      <p className="muted small">{t('assistant.hint')}</p>

      <div className="card stack-tight">
        <h2>{t('assistant.buy_title', { day: tomorrowText })}</h2>
        {plan.load_percent !== 0 && (
          <p className="note load-note">
            {t(plan.load_percent > 0 ? 'assistant.load_more' : 'assistant.load_less', { n: Math.abs(plan.load_percent) })}
          </p>
        )}
        {plan.rows.length === 0 ? (
          <p className="muted">{t('assistant.nothing_to_buy')}</p>
        ) : (
          <>
            {plan.rows.map((r) => (
              <div key={r.product_id} className="buy-row">
                <div className="grow">
                  <strong>{localName(r)}</strong>
                  <div className="muted small">
                    {t('assistant.daily', { qty: formatQty(r.daily), unit: t(`units.${r.unit}`) })} · {t('assistant.left', { qty: formatQty(r.remaining), unit: t(`units.${r.unit}`) })}
                  </div>
                </div>
                <div className="right">
                  <strong className="tone-accent">{formatQty(r.buy)} {t(`units.${r.unit}`)}</strong>
                  {r.approx_sum != null && <span className="muted small">≈ <Money dirams={r.approx_sum} currency={false} /></span>}
                </div>
              </div>
            ))}
            {plan.total != null && (
              <div className="row-between buy-total">
                <strong>{t('assistant.approx_total')}</strong>
                <Money dirams={plan.total} />
              </div>
            )}
            <button type="button" className="primary" onClick={copy}>{t('assistant.copy')}</button>
          </>
        )}
      </div>

      {tips && (
        <div className="stack-tight">
          <h2>{t('assistant.tips_title')}</h2>
          {tips.length === 0 && <p className="card muted">{t('assistant.all_good')}</p>}
          {tips.map((tip, i) => {
            const [icon, color] = TIP_STYLE[tip.kind] ?? ['info', 'blue']
            return (
              <div key={i} className="card tip">
                <span className={`tip-icon tip-${color}`}><Icon name={icon} size={18} /></span>
                <div className="grow">
                  <strong>{t(`assistant.kind_${tip.kind}`)}</strong>
                  <div className="tip-text"><TipText tip={tip} /></div>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}
