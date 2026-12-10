// Раздел «Ещё»: карточка сотрудника, разрешённые пункты меню, тема и «Мой доступ».
import Link from 'next/link'
import Icon from '../components/Icon'
import Segmented from '../components/Segmented'
import { useAuth } from '../hooks/useAuth'
import { usePrint } from '../hooks/usePrint'
import { useI18n } from '../hooks/useI18n'
import { useSettings } from '../hooks/useSettings'
import { isShownInMore, MORE_MENU, RARE_COLLAPSE_FROM } from '../navigation'

export default function MorePage() {
  const { t } = useI18n()
  const { me, can, logout } = useAuth()
  const { theme, setTheme } = useSettings()
  const { paper, setPaper, autoPrint, setAutoPrint } = usePrint()
  const { user } = me
  const shift = user.shift_start && user.shift_end && user.shift_start !== user.shift_end
  const items = MORE_MENU.filter((item) => isShownInMore(item, can))
  const split = items.length >= RARE_COLLAPSE_FROM - 4 // в «Ещё» нет 5 нижних пунктов
  const link = (item) => (
    <Link key={item.path} href={item.path}>
      <span className="menu-icon"><Icon name={item.icon} size={18} /></span>
      <span className="grow">{t(item.label)}</span>
      <Icon name="chevron" size={18} />
    </Link>
  )

  return (
    <section className="stack">
      <div className="card profile">
        <div className="avatar big">{user.name.charAt(0).toUpperCase()}</div>
        <div className="grow">
          <strong className="profile-name">{user.name}</strong>
          <div className="muted small">
            @{user.login}
            {shift && ` · ${t('users.shift_short')} ${user.shift_start}–${user.shift_end}`}
          </div>
        </div>
        <span className={`badge role-${user.role}`}>{t(`roles.${user.role}`)}</span>
      </div>

      <nav className="card menu-list" aria-label={t('nav.more')}>
        {(split ? items.filter((i) => !i.rare) : items).map(link)}
      </nav>

      {split && items.some((i) => i.rare) && (
        <nav className="card menu-list" aria-label={t('side.other')}>
          <h2 className="list-title">{t('side.other')}</h2>
          {items.filter((i) => i.rare).map(link)}
        </nav>
      )}

      <nav className="card menu-list" aria-label={t('more.logout')}>
        <button type="button" className="logout" onClick={logout}>
          <span className="menu-icon"><Icon name="logout" size={18} /></span>
          {t('more.logout')}
        </button>
      </nav>

      {user.role !== 'owner' && (
        <div className="card">
          <h2>{t('more.my_access')}</h2>
          <ul className="plain-list">
            {user.permissions.map((p) => (
              <li key={p}><span className="tone-income"><Icon name="check" size={18} strokeWidth={2.4} /></span>{t(`perms.${p}`)}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="card stack-tight">
        <h2>{t('theme.title')}</h2>
        <Segmented label={t('theme.title')} value={theme} onChange={setTheme} options={[
          { value: 'light', label: t('theme.light') },
          { value: 'dark', label: t('theme.dark') },
          { value: 'system', label: t('theme.system') },
        ]} />
      </div>

      {can('sales') && (
        <div className="card stack-tight">
          <h2>{t('print.title')}</h2>
          <Segmented label={t('print.paper')} value={paper} onChange={setPaper} options={[
            { value: '58', label: '58 мм' }, { value: '80', label: '80 мм' }, { value: 'a4', label: t('print.a4') },
          ]} />
          <label className="check">
            <input type="checkbox" checked={autoPrint} onChange={(e) => setAutoPrint(e.target.checked)} />
            <span>{t('print.auto')}<span className="hint block">{t('print.auto_hint')}</span></span>
          </label>
        </div>
      )}
    </section>
  )
}
