// Экран «Вход». Если сотрудника выкинуло (кончилась смена, отключили доступ) — показываем причину.
import { useEffect, useState } from 'react'
import AuthLayout from '../components/AuthLayout'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'

import { api } from '../services/api'

const CLOSED = ['subscription_expired', 'tenant_disabled'] // закрыл администратор программы

export default function LoginPage({ onBack }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { login, notice } = useAuth()
  const [form, setForm] = useState({ login: '', password: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await login(form.login, form.password)
      localStorage.setItem('loggedInBefore', '1') // в следующий раз сразу вход, без сайта
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  const shown = error || (notice && notice !== 'not_authenticated' ? { code: notice } : null)
  // Доступ закрыт (срок кончился или отключили) — показываем, как связаться с администратором программы
  const [info, setInfo] = useState(null)
  const closed = shown && CLOSED.includes(shown.code)
  useEffect(() => { if (closed && !info) api.get('/public/info').then(setInfo).catch(() => {}) }, [closed, info])
  const contacts = [
    info?.phone && { href: `tel:${info.phone.replace(/[^\d+]/g, '')}`, label: `📞 ${info.phone}` },
    info?.whatsapp && { href: `https://wa.me/${info.whatsapp.replace(/[^\d]/g, '')}`, label: 'WhatsApp' },
    info?.telegram && { href: `https://t.me/${info.telegram.replace(/^@/, '')}`, label: 'Telegram' },
  ].filter(Boolean)

  return (
    <AuthLayout onBack={onBack}>
      <form className="auth-card" onSubmit={submit}>
        <h2>{t('login.title')}</h2>
        <p className="muted">{t('login.hint')}</p>
        <label className="field">
          {t('login.login')}
          <input value={form.login} onChange={update('login')} required autoCapitalize="none" autoComplete="username" autoFocus />
        </label>
        <label className="field">
          {t('login.password')}
          <input type="password" value={form.password} onChange={update('password')} required autoComplete="current-password" />
        </label>
        {shown && <p className="alert" role="alert">{errorText(shown)}</p>}
        {shown && CLOSED.includes(shown.code) && contacts.length > 0 && (
          <div className="login-contacts">
            <span className="muted small">{t('login.contact_admin')}</span>
            {contacts.map((c) => <a key={c.label} href={c.href} target="_blank" rel="noreferrer" className="button-link">{c.label}</a>)}
          </div>
        )}
        <button className="primary big" disabled={busy}>{t('login.submit')}</button>
      </form>
    </AuthLayout>
  )
}
