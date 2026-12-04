// Окно сотрудника: имя, логин, пароль, роль, 18 галочек прав, рабочее время, доступ, удаление.
import { useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useDanger } from '../hooks/useDanger'
import { api } from '../services/api'
import Sheet from './Sheet'

export default function UserSheet({ user, rolesInfo, onClose, onSaved }) {
  const confirmDanger = useDanger()
  const { t } = useI18n()
  const errorText = useErrorText()
  const { me } = useAuth()
  const actor = me.user
  const isNew = !user
  const isSelf = user?.id === actor.id
  const actorIsOwner = actor.role === 'owner'

  // Какие галочки показывать: владельцу — все; остальным — свои права и уже выданные этому сотруднику.
  const allowed = new Set(actorIsOwner ? rolesInfo.permissions : [...actor.permissions, ...(user?.permissions ?? [])])
  const visiblePerms = rolesInfo.permissions.filter((p) => allowed.has(p))
  const roleDefaults = (role) => rolesInfo.roles.find((r) => r.key === role).permissions.filter((p) => allowed.has(p))
  const roleOptions = rolesInfo.roles.map((r) => r.key).filter((r) => actorIsOwner || r !== 'owner')

  const [form, setForm] = useState({
    name: user?.name ?? '',
    login: user?.login ?? '',
    password: '',
    role: user?.role ?? 'user',
    permissions: new Set(user?.permissions ?? roleDefaults('user')),
    shift_start: user?.shift_start ?? '',
    shift_end: user?.shift_end ?? '',
    is_active: user?.is_active ?? true,
  })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const set = (field, value) => setForm((f) => ({ ...f, [field]: value }))
  const changeRole = (role) => setForm((f) => ({ ...f, role, permissions: new Set(roleDefaults(role)) }))
  const togglePerm = (p) =>
    setForm((f) => {
      const next = new Set(f.permissions)
      next.has(p) ? next.delete(p) : next.add(p)
      return { ...f, permissions: next }
    })

  const run = async (action, doneText = 'common.saved') => {
    setBusy(true)
    setError(null)
    try {
      await action()
      onSaved(doneText)
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  const save = (e) => {
    e.preventDefault()
    const body = { name: form.name, login: form.login }
    if (!isSelf) {
      Object.assign(body, {
        role: form.role,
        is_active: form.is_active,
        shift_start: form.shift_start || null,
        shift_end: form.shift_end || null,
      })
      if (form.role !== 'owner') body.permissions = [...form.permissions]
    }
    if (form.password) body.password = form.password
    run(() => (isNew ? api.post('/users', body) : api.patch(`/users/${user.id}`, body)))
  }

  const remove = () => {
    confirmDanger({ title: t('users.delete_confirm', { name: user.name }), run: (h) => api.del(`/users/${user.id}`, h) })
      .then((ok) => ok && run(async () => {}, 'common.deleted'))
  }

  const defaults = form.role === 'owner' ? [] : roleDefaults(form.role)
  const custom = defaults.length !== form.permissions.size || defaults.some((p) => !form.permissions.has(p))

  return (
    <Sheet title={isNew ? t('users.new') : t('users.edit')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <label className="field">
          {t('users.name')}
          <input value={form.name} onChange={(e) => set('name', e.target.value)} required maxLength={80} />
        </label>
        <div className={isSelf ? '' : 'grid-2'}>
          <label className="field">
            {t('users.login')}
            <input value={form.login} onChange={(e) => set('login', e.target.value)} required minLength={3} maxLength={32} autoCapitalize="none" />
          </label>
          {!isSelf && (
            <label className="field">
              {isNew ? t('users.password') : t('users.password_keep')}
              <input type="password" value={form.password} onChange={(e) => set('password', e.target.value)}
                required={isNew} minLength={6} autoComplete="new-password" placeholder={isNew ? '' : t('users.password_keep_hint')} />
            </label>
          )}
        </div>

        {!isSelf && (
          <>
            <div className="field">
              {t('users.role')}
              <div className="chips" role="group" aria-label={t('users.role')}>
                {roleOptions.map((r) => (
                  <button key={r} type="button" className={`chip ${form.role === r ? 'active' : ''}`}
                    aria-pressed={form.role === r} onClick={() => changeRole(r)}>
                    {t(`roles.${r}`)}
                  </button>
                ))}
              </div>
            </div>
            {form.role !== 'owner' && (
              <fieldset className="perm-list">
                <legend>
                  {t('users.permissions')} · <strong>{form.permissions.size}/{rolesInfo.permissions.length}{custom && ` ✎ ${t('users.custom')}`}</strong>
                </legend>
                {visiblePerms.map((p) => (
                  <label key={p} className="check">
                    <input type="checkbox" checked={form.permissions.has(p)} onChange={() => togglePerm(p)} />
                    {t(`perms.${p}`)}
                  </label>
                ))}
              </fieldset>
            )}
            {form.role !== 'owner' && (
              <fieldset className="plain">
                <legend>{t('users.shift')}</legend>
                <div className="grid-2">
                  <label className="field inline">
                    {t('users.shift_from')}
                    <input type="time" value={form.shift_start} onChange={(e) => set('shift_start', e.target.value)} />
                  </label>
                  <label className="field inline">
                    {t('users.shift_to')}
                    <input type="time" value={form.shift_end} onChange={(e) => set('shift_end', e.target.value)} />
                  </label>
                </div>
              </fieldset>
            )}
            <label className="check boxed">
              <input type="checkbox" checked={form.is_active} onChange={(e) => set('is_active', e.target.checked)} />
              {t('users.active')}
            </label>
          </>
        )}

        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className="primary" disabled={busy}>{t('common.save')}</button>
        </div>
        {!isNew && !isSelf && (
          <button type="button" className="danger" onClick={remove} disabled={busy}>{t('users.delete')}</button>
        )}
      </form>
    </Sheet>
  )
}
