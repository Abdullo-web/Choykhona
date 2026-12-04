// Экран «Вход». Если сотрудника выкинуло (кончилась смена, отключили доступ) — показываем причину.
import { useState } from 'react'
import AuthLayout from '../components/AuthLayout'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'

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
        <button className="primary big" disabled={busy}>{t('login.submit')}</button>
      </form>
    </AuthLayout>
  )
}
