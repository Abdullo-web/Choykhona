// Боковое меню для компьютера (экран от 1024 px): главное на виду, редкое — в свёрнутом «Другое».
// На телефоне скрыто — там нижнее меню.
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { useUnread } from '../hooks/useUnread'
import { useState } from 'react'
import { BOTTOM_NAV, isAllowed, isShownInMore, MORE_MENU, RARE_COLLAPSE_FROM } from '../navigation'
import Icon from './Icon'
import Logo from './Logo'

const SALE_PAGES = ['/sale', '/tables', '/menu']
const isActive = (path, pathname) => (path === '/' ? pathname === '/' : path === '/sale' ? SALE_PAGES.includes(pathname) : pathname === path)

export default function Sidebar() {
  const { t } = useI18n()
  const { me, can, logout } = useAuth()
  const pathname = usePathname()
  const unread = useUnread('/notifications/unread', can('users'))
  const main = BOTTOM_NAV.filter((i) => i.path !== '/more' && isAllowed(i, can))
  const more = MORE_MENU.filter((i) => isShownInMore(i, can))
  const badge = { '/chat': unread.chat }
  // Главное — на виду; редкое (категории, журнал, пароль…) — в «Другое», если пунктов много
  const collapse = main.length + more.length >= RARE_COLLAPSE_FROM
  const often = collapse ? more.filter((i) => !i.rare) : more
  const rare = collapse ? more.filter((i) => i.rare) : []
  const [rareOpen, setRareOpen] = useState(() => localStorage.getItem('sideRare') === '1')
  const showRare = rareOpen || rare.some((i) => isActive(i.path, pathname))
  const toggleRare = () => { localStorage.setItem('sideRare', rareOpen ? '0' : '1'); setRareOpen(!rareOpen) }

  const item = (i) => (
    <Link key={i.path} href={i.path} className={`side-link${isActive(i.path, pathname) ? ' active' : ''}`}
      aria-current={isActive(i.path, pathname) ? 'page' : undefined}>
      <Icon name={i.icon} size={20} />
      <span className="grow">{t(i.label)}</span>
      {badge[i.path] > 0 && <span className="side-badge">{badge[i.path]}</span>}
    </Link>
  )

  return (
    <aside className="sidebar" aria-label={t('nav.more')}>
      <Link href="/" className="side-brand">
        <Logo size={36} />
        <span className="side-brand-text">
          <strong>{t('app.title')}</strong>
          <span className="muted small">{me.tenant.name}</span>
        </span>
      </Link>
      <nav className="side-nav">
        {main.map(item)}
        {often.length > 0 && <div className="side-sep" />}
        {often.map(item)}
        {rare.length > 0 && (
          <button type="button" className="side-link side-toggle" aria-expanded={showRare} onClick={toggleRare}>
            <Icon name="more" size={20} />
            <span className="grow">{t('side.other')}</span>
            <span className="day-group-arrow" aria-hidden="true">▾</span>
          </button>
        )}
        {showRare && rare.map(item)}
        <div className="side-sep" />
        {item({ path: '/more', icon: 'categories', label: 'side.settings' })}
      </nav>
      <div className="side-user">
        <span className="avatar">{me.user.name.charAt(0).toUpperCase()}</span>
        <span className="grow side-user-text">
          <strong>{me.user.name}</strong>
          <span className="muted small">{t(`roles.${me.user.role}`)}</span>
        </span>
        <button type="button" className="icon-button" aria-label={t('more.logout')} onClick={logout}><Icon name="logout" size={20} /></button>
      </div>
    </aside>
  )
}
