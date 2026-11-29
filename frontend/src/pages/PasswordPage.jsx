// «Сменить пароль». После смены другие устройства этого человека выходят.
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

export default function PasswordPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const navigate = useNavigate()
  const [form, setForm] = useState({ current_password: '', new_password: '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    setBusy(true)
    try {
      await api.post('/auth/change-password', form)
      toast(t('password.done'))
      navigate('/more')
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <form className="card stack" onSubmit={submit}>
      <p className="muted">{t('password.hint')}</p>
      <label className="field">
        {t('password.current')}
        <input type="password" required autoComplete="current-password" value={form.current_password}
          onChange={(e) => setForm({ ...form, current_password: e.target.value })} />
      </label>
      <label className="field">
        {t('password.new')}
        <input type="password" required minLength={6} autoComplete="new-password" value={form.new_password}
          onChange={(e) => setForm({ ...form, new_password: e.target.value })} />
        <span className="hint">{t('setup.password_hint')}</span>
      </label>
      {error && <p className="alert" role="alert">{errorText(error)}</p>}
      <button className="primary big" disabled={busy}>{t('common.save')}</button>
    </form>
  )
}
