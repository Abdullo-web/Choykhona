// Раздел «Сотрудники и доступ» (право «users»): список и окно сотрудника.
import { useCallback, useEffect, useState } from 'react'
import UserSheet from '../components/UserSheet'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

export default function UsersPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { refresh } = useAuth()
  const [users, setUsers] = useState(null)
  const [rolesInfo, setRolesInfo] = useState(null)
  const [error, setError] = useState(null)
  const [editing, setEditing] = useState(null) // null — закрыто, 'new' — новый, объект — изменить

  const load = useCallback(async () => {
    try {
      const [list, roles] = await Promise.all([api.get('/users'), api.get('/users/roles')])
      setUsers(list)
      setRolesInfo(roles)
    } catch (err) {
      setError(err)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const onSaved = (doneText) => {
    setEditing(null)
    toast(t(doneText))
    load()
    refresh()
  }

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!users) return <p className="muted">{t('common.loading')}</p>

  const total = rolesInfo.permissions.length
  return (
    <section className="stack">
      <p className="muted small">{t('users.hint')}</p>
      <button type="button" className="primary big" onClick={() => setEditing('new')}>{t('users.add')}</button>
      <div className="card list">
        {users.map((u) => {
          const shift = u.shift_start && u.shift_end && u.shift_start !== u.shift_end
          return (
            <button key={u.id} type="button" className="list-row" onClick={() => setEditing(u)}>
              <div className={`avatar ${u.is_active ? '' : 'off'}`}>{u.name.charAt(0).toUpperCase()}</div>
              <div className="grow">
                <strong>{u.name}</strong>
                <div className="muted small">
                  @{u.login}
                  {shift && ` · 🕘 ${u.shift_start}–${u.shift_end}`}
                  {!u.is_active && ` · ${t('users.off')}`}
                </div>
              </div>
              <div className="right">
                <span className={`badge role-${u.role}`}>{t(`roles.${u.role}`)}</span>
                <div className="muted small">
                  {u.permissions.length}/{total}
                  {u.is_custom && ' ✎'}
                </div>
              </div>
            </button>
          )
        })}
      </div>
      {editing && (
        <UserSheet user={editing === 'new' ? null : editing} rolesInfo={rolesInfo}
          onClose={() => setEditing(null)} onSaved={onSaved} />
      )}
    </section>
  )
}
