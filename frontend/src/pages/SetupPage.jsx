// Экран «Первый запуск»: база пустая — создаём владельца.
import { useState } from 'react'
import AuthLayout from '../components/AuthLayout'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'

export default function SetupPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { setup, refresh } = useAuth()
  const [form, setForm] = useState({ name: '', login: '', password: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value })

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await setup(form)
    } catch (err) {
      if (err.code === 'already_set_up') return refresh()
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthLayout>
      <form className="auth-card" onSubmit={submit}>
        <h2>{t('setup.title')}</h2>
        <p className="muted">{t('setup.hint')}</p>
        <label className="field">
          {t('setup.name')}
          <input value={form.name} onChange={update('name')} required maxLength={80} autoFocus />
        </label>
        <label className="field">
          {t('setup.login')}
          <input value={form.login} onChange={update('login')} required minLength={3} maxLength={32} autoCapitalize="none" />
          <span className="hint">{t('setup.login_hint')}</span>
        </label>
        <label className="field">
          {t('setup.password')}
          <input type="password" value={form.password} onChange={update('password')} required minLength={6} autoComplete="new-password" />
          <span className="hint">{t('setup.password_hint')}</span>
        </label>
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <button className="primary big" disabled={busy}>{t('setup.submit')}</button>
      </form>
    </AuthLayout>
  )
}
