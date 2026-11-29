// Карта гостя в его телефоне. Обновляется сама: кассир продал — через несколько секунд пиала «встаёт» на карту.
import { useCallback, useEffect, useRef, useState } from 'react'
import LangSwitch from '../components/LangSwitch'
import LoyaltyCard3D from '../components/LoyaltyCard3D'
import { useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { formatDateTime } from '../services/format'

const REFRESH_MS = 12000
const num = (n) => String(n).replace('.', ',')

export default function GuestCardPage({ token }) {
  const { t, lang } = useI18n()
  const [card, setCard] = useState(null)
  const [missing, setMissing] = useState(false)
  const [news, setNews] = useState(null) // «+1 штамп!» / «Подарок готов!»
  const [popIndex, setPopIndex] = useState(null)
  const prev = useRef(null)

  const load = useCallback(() => {
    api.get(`/public/cards/${token}`).then((data) => {
      const before = prev.current
      if (before && data.stamps > before.stamps) {
        setPopIndex(Math.ceil(data.stamps) - 1)
        setNews(data.rewards_ready > before.rewards_ready
          ? t('loyalty.guest_reward_now')
          : t('loyalty.guest_plus', { n: num(data.stamps - before.stamps) }))
        setTimeout(() => setNews(null), 5000)
      } else if (before && data.rewards > before.rewards) {
        setNews(t('loyalty.guest_enjoy'))
        setTimeout(() => setNews(null), 5000)
      }
      prev.current = data
      setCard(data)
    }).catch((err) => err.status === 404 && setMissing(true))
  }, [token, t])

  useEffect(() => {
    load()
    const timer = setInterval(() => document.visibilityState === 'visible' && load(), REFRESH_MS)
    const onShow = () => document.visibilityState === 'visible' && load()
    document.addEventListener('visibilitychange', onShow)
    return () => { clearInterval(timer); document.removeEventListener('visibilitychange', onShow) }
  }, [load])

  // Значок на экране телефона должен открывать именно эту карту
  useEffect(() => {
    const link = document.querySelector('link[rel="manifest"]')
    if (link) link.href = `/api/public/cards/${token}/manifest.webmanifest`
  }, [token])

  useEffect(() => {
    if (card) document.title = `${lang === 'tj' ? card.program.name_tj : card.program.name_ru} · ${card.tenant_name}`
  }, [card, lang])

  if (missing) {
    return (
      <div className="guest-page lc-theme-cobalt">
        <div className="guest-inner"><p className="guest-empty">{t('loyalty.guest_missing')}</p></div>
      </div>
    )
  }
  if (!card) return <div className="guest-page lc-theme-cobalt"><p className="guest-empty">{t('common.loading')}</p></div>

  const p = card.program
  const pick = (ru, tj) => (lang === 'tj' ? tj : ru)
  const standalone = window.matchMedia?.('(display-mode: standalone)').matches || navigator.standalone
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent)

  return (
    <div className={`guest-page lc-theme-${p.theme}`}>
      <div className="guest-inner">
        <header className="guest-top">
          <span className="guest-tenant">{card.tenant_name}</span>
          <LangSwitch />
        </header>

        {news && <div className="guest-news" role="status">{news}</div>}

        <LoyaltyCard3D tenantName={card.tenant_name} programName={pick(p.name_ru, p.name_tj)}
          reward={pick(p.reward_ru, p.reward_tj)} needed={p.stamps_needed} stamps={card.stamps} guestName={card.name}
          code={card.code} qrValue={window.location.href.split('?')[0]} theme={p.theme} popIndex={popIndex} />
        <p className="guest-hint">{t('loyalty.tap_to_flip')}</p>

        {card.rewards_ready > 0 && (
          <div className="guest-panel guest-ready">
            <strong>🎁 {t('loyalty.guest_reward_ready')}</strong>
            <span>{pick(p.reward_ru, p.reward_tj)} — {t('loyalty.guest_show')}</span>
          </div>
        )}

        <section className="guest-panel">
          <h2>{t('loyalty.how_title')}</h2>
          <p>{t('loyalty.how_text', { n: p.stamps_needed, reward: pick(p.reward_ru, p.reward_tj) })}</p>
          <div className="guest-dishes">
            {p.dishes.map((d) => <span key={d.id} className="guest-dish">{pick(d.name_ru, d.name_tj)}</span>)}
          </div>
          <p className="guest-muted">{t('loyalty.how_half')}</p>
        </section>

        {card.events.length > 0 && (
          <section className="guest-panel">
            <h2>{t('loyalty.history')}</h2>
            <ul className="guest-history">
              {card.events.map((e, i) => (
                <li key={i}>
                  <span>{t(`loyalty.ev_${e.kind}`, { n: num(e.stamps) })}</span>
                  <span className="guest-muted">{formatDateTime(e.created_at)}</span>
                </li>
              ))}
            </ul>
            {card.rewards > 0 && <p className="guest-muted">{t('loyalty.rewards_got', { n: card.rewards })}</p>}
          </section>
        )}

        {!standalone && (
          <section className="guest-panel">
            <h2>📲 {t('loyalty.home_title')}</h2>
            <p>{t(ios ? 'loyalty.home_ios' : 'loyalty.home_android')}</p>
          </section>
        )}
      </div>
    </div>
  )
}
