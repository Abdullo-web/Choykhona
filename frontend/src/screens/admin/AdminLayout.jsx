// Каркас админки хозяина программы: своя шапка («Админка»), своё меню — Обзор, Чайханы, Оплаты, Настройки.
// Хозяин программы попадает сюда сразу после входа; чайхана ему не нужна.
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import Icon from '../../components/Icon'
import LangSwitch from '../../components/LangSwitch'
import Logo from '../../components/Logo'
import { useAuth } from '../../hooks/useAuth'
import { useUnread } from '../../hooks/useUnread'
import { useI18n } from '../../hooks/useI18n'

export const ADMIN_NAV = [
  { path: '/admin', icon: 'home', label: 'admin.nav_overview' },
  { path: '/admin/tenants', icon: 'stock', label: 'admin.nav_tenants', badge: 'pending_tenants' },
  { path: '/admin/messages', icon: 'chat', label: 'admin.nav_messages', badge: 'chat' },
  { path: '/admin/notices', icon: 'bell', label: 'admin.nav_notices' },
  { path: '/admin/payments', icon: 'money', label: 'admin.nav_payments' },
  { path: '/admin/settings', icon: 'categories', label: 'admin.nav_settings' },
]

export default function AdminLayout({ children }) {
  const { t } = useI18n()
  const { me, logout } = useAuth()
  const pathname = usePathname()
  const unread = useUnread('/platform/messages/unread')
  const current = ADMIN_NAV.find((i) => i.path === pathname) ?? ADMIN_NAV[0]
  return (
    <div className="app admin-app">
      <aside className="sidebar" aria-label={t('admin.badge')}>
        <Link href="/admin" className="side-brand">
          <Logo size={36} />
          <span className="side-brand-text">
            <strong>{t('app.title')}</strong>
            <span className="admin-chip side-chip">{t('admin.badge')}</span>
          </span>
        </Link>
        <nav className="side-nav">
          {ADMIN_NAV.map((item) => (
            <Link key={item.path} href={item.path} className={`side-link${pathname === item.path ? ' active' : ''}`}
              aria-current={pathname === item.path ? 'page' : undefined}>
              <Icon name={item.icon} size={20} />
              <span className="grow">{t(item.label)}</span>
              {item.badge && unread[item.badge] > 0 && <span className="side-badge">{unread[item.badge]}</span>}
            </Link>
          ))}
        </nav>
        <div className="side-user">
          <span className="avatar">{(me?.user?.name || 'A').charAt(0).toUpperCase()}</span>
          <span className="grow side-user-text">
            <strong>{me?.user?.name}</strong>
            <span className="muted small">@{me?.user?.login}</span>
          </span>
          <button type="button" className="icon-button" aria-label={t('more.logout')} onClick={logout}><Icon name="logout" size={20} /></button>
        </div>
      </aside>
      <header className="header">
        <div className="header-row admin-row">
          <Logo size={32} />
          <div className="header-title">{t(current.label)}</div>
          <span className="admin-chip">{t('admin.badge')}</span>
          <LangSwitch />
          <button type="button" className="header-icon bordered" aria-label={t('more.logout')} onClick={logout}><Icon name="logout" /></button>
        </div>
      </header>
      <main className={`content admin-content page-admin-${pathname.split('/')[2] || 'overview'}`}>{children}</main>
      <nav className="bottom-nav" style={{ gridTemplateColumns: `repeat(${ADMIN_NAV.length}, minmax(0, 1fr))` }}>
        {ADMIN_NAV.map((item) => (
          <Link key={item.path} href={item.path} className={pathname === item.path ? 'active' : undefined}
            aria-current={pathname === item.path ? 'page' : undefined}>
            <span className="nav-icon-wrap"><Icon name={item.icon} />{item.badge && unread[item.badge] > 0 && <span className="nav-badge">{unread[item.badge]}</span>}</span>
            <span>{t(item.label)}</span>
          </Link>
        ))}
      </nav>
    </div>
  )
}
