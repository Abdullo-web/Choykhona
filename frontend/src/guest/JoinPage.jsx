// «Взять карту»: гость отсканировал QR на стойке, вписал имя — и карта уже в его телефоне.
import { useEffect, useState } from 'react'
import LangSwitch from '../components/LangSwitch'
import LoyaltyCard3D from '../components/LoyaltyCard3D'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { saveCard, savedCards } from './storage'

export default function JoinPage({ token }) {
  const { t, lang } = useI18n()
  const errorText = useErrorText()
  const [info, setInfo] = useState(null)
  const [missing, setMissing] = useState(false)
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const existing = savedCards()[token]

  useEffect(() => {
    api.get(`/public/join/${token}`).then(setInfo).catch(() => setMissing(true))
  }, [token])

  const submit = async (e) => {
    e.preventDefault()
    if (!name.trim()) return
    setBusy(true)
    setError(null)
    try {
      const { token: cardToken } = await api.post(`/public/join/${token}`, { name, phone })
      saveCard(token, cardToken)
      window.location.replace(`/c/${cardToken}`)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  if (missing) {
    return <div className="guest-page lc-theme-cobalt"><p className="guest-empty">{t('loyalty.join_missing')}</p></div>
  }
  if (!info) return <div className="guest-page lc-theme-cobalt"><p className="guest-empty">{t('common.loading')}</p></div>

  const p = info.program
  const pick = (ru, tj) => (lang === 'tj' ? tj : ru)

  return (
    <div className={`guest-page lc-theme-${p.theme}`}>
      <div className="guest-inner">
        <header className="guest-top">
          <span className="guest-tenant">{info.tenant_name}</span>
          <LangSwitch />
        </header>
        <h1 className="guest-h1">{t('loyalty.join_title')}</h1>
        <LoyaltyCard3D tenantName={info.tenant_name} programName={pick(p.name_ru, p.name_tj)}
          reward={pick(p.reward_ru, p.reward_tj)} needed={p.stamps_needed} stamps={0} guestName={name}
          theme={p.theme} flippable={false} />
        <p className="guest-hint">{t('loyalty.how_text', { n: p.stamps_needed, reward: pick(p.reward_ru, p.reward_tj) })}</p>

        {existing ? (
          <a className="guest-button" href={`/c/${existing}`}>{t('loyalty.open_my_card')}</a>
        ) : (
          <form className="guest-panel guest-form" onSubmit={submit}>
            <label>{t('loyalty.your_name')}
              <input value={name} maxLength={60} autoComplete="given-name" required onChange={(e) => setName(e.target.value)} />
            </label>
            <label>{t('loyalty.your_phone')}
              <input type="tel" value={phone} maxLength={30} autoComplete="tel" onChange={(e) => setPhone(e.target.value)} />
            </label>
            {error && <p className="guest-error" role="alert">{errorText(error)}</p>}
            <button type="submit" className="guest-button" disabled={busy || !name.trim()}>{t('loyalty.get_card')}</button>
            <p className="guest-muted">{t('loyalty.join_note')}</p>
          </form>
        )}
      </div>
    </div>
  )
}
