// «Сменить пароль». После смены другие устройства этого человека выходят.
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

function LoginsCard() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [rows, setRows] = useState(null)
  const [error, setError] = useState(null)
  const load = () => api.get('/auth/my-logins').then(setRows).catch(setError)
  useEffect(() => { load() }, [])
  const logoutAll = async () => {
    if (!window.confirm(t('sessions.confirm'))) return
    try {
      await api.post('/auth/logout-all')
      toast(t('sessions.done'))
      load()
    } catch (err) { setError(err) }
  }
  const when = (iso) => new Date(iso).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
  return (
    <div className="card stack-tight">
      <h2>{t('sessions.title')}</h2>
      <p className="muted small">{t('sessions.hint')}</p>
      {error && <p className="alert">{errorText(error)}</p>}
      {rows && (
        <ul className="login-list">
          {rows.slice(0, 12).map((r, i) => (
            <li key={i} className={r.result === 'login' ? '' : 'login-bad'}>
              <span className="grow"><strong>{r.device || '—'}</strong><span className="muted small block">{when(r.created_at)} · {r.ip}</span></span>
              <span className="small strong">{t(`journal.results.${r.result}`)}</span>
            </li>
          ))}
        </ul>
      )}
      <button type="button" className="danger" onClick={logoutAll}>{t('sessions.logout_all')}</button>
    </div>
  )
}

function OwnerPinCard() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { me, refresh } = useAuth()
  const has = me.tenant.has_owner_pin
  const [form, setForm] = useState({ current_password: '', pin: '' })
  const [error, setError] = useState(null)
  const save = async (pin) => {
    setError(null)
    try {
      await api.put('/auth/owner-pin', { current_password: form.current_password, pin })
      toast(t(pin ? 'pin.saved' : 'pin.removed'))
      setForm({ current_password: '', pin: '' })
      refresh()
    } catch (err) { setError(err) }
  }
  return (
    <form className="card stack" onSubmit={(e) => { e.preventDefault(); save(form.pin) }}>
      <h2>{t('pin.title')}</h2>
      <p className="muted small">{t(has ? 'pin.on' : 'pin.off')}</p>
      <label className="field">{t('pin.new')}
        <input className="pin-input" type="password" inputMode="numeric" autoComplete="off" maxLength={6} placeholder="••••"
          value={form.pin} onChange={(e) => setForm({ ...form, pin: e.target.value.replace(/\D/g, '') })} />
      </label>
      <label className="field">{t('password.current')}
        <input type="password" required autoComplete="current-password" value={form.current_password}
          onChange={(e) => setForm({ ...form, current_password: e.target.value })} />
      </label>
      {error && <p className="alert" role="alert">{errorText(error)}</p>}
      <div className={has ? 'grid-2' : ''}>
        {has && <button type="button" className="danger" disabled={!form.current_password} onClick={() => save(null)}>{t('pin.remove')}</button>}
        <button className="primary" disabled={form.pin.length < 4 || !form.current_password}>{t(has ? 'pin.change' : 'pin.set')}</button>
      </div>
    </form>
  )
}

export default function PasswordPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const router = useRouter()
  const { me } = useAuth()
  const isOwner = me?.user?.role === 'owner'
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
      router.push('/more')
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <div className="stack">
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
    <LoginsCard />
    {isOwner && <OwnerPinCard />}
    </div>
  )
}
