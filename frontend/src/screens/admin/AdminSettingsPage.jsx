// Настройки программы: цена подписки, сколько месяцев бесплатно, открыта ли регистрация,
// телефон / WhatsApp / Telegram — всё это сразу видно на сайте.
import { useEffect, useState } from 'react'
import { useErrorText, useI18n } from '../../hooks/useI18n'
import { useToast } from '../../hooks/useToast'
import { api } from '../../services/api'
import { formatDirams, parseMoney } from '../../services/format'

export default function AdminSettingsPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [form, setForm] = useState(null)
  const [price, setPrice] = useState('')
  const [error, setError] = useState(null)
  useEffect(() => {
    api.get('/platform/settings').then((s) => { setForm(s); setPrice(s.price_month ? formatDirams(s.price_month) : '') }).catch(setError)
  }, [])
  if (!form) return error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })

  const save = async (e) => {
    e.preventDefault()
    try {
      setForm(await api.put('/platform/settings', { ...form, price_month: parseMoney(price) ?? 0, trial_months: Number(form.trial_months) || 0 }))
      toast(t('common.saved'))
    } catch (err) { setError(err) }
  }

  return (
    <form className="stack" onSubmit={save}>
      <div className="card stack-tight">
        <h2>{t('admin.s_subscription')}</h2>
        <label className="field">{t('admin.s_price')}<input inputMode="decimal" value={price} placeholder="0,00" onChange={(e) => setPrice(e.target.value)} /></label>
        <label className="field">{t('admin.s_trial')}<input inputMode="numeric" value={form.trial_months} onChange={set('trial_months')} /></label>
        <label className="check"><input type="checkbox" checked={form.signup_open} onChange={set('signup_open')} />
          <span>{t('admin.s_open')}<span className="hint block">{t('admin.s_open_hint')}</span></span></label>
      </div>
      <div className="card stack-tight">
        <h2>{t('admin.s_contacts')}</h2>
        <p className="hint">{t('admin.s_contacts_hint')}</p>
        <label className="field">{t('suppliers.phone')}<input type="tel" value={form.phone} maxLength={30} placeholder="+992 …" onChange={set('phone')} /></label>
        <label className="field">WhatsApp<input type="tel" value={form.whatsapp} maxLength={30} placeholder="+992 …" onChange={set('whatsapp')} /></label>
        <label className="field">Telegram<input value={form.telegram} maxLength={60} placeholder="@имя" onChange={set('telegram')} /></label>
      </div>
      {error && <p className="alert">{errorText(error)}</p>}
      <button className="primary big">{t('common.save')}</button>
    </form>
  )
}
