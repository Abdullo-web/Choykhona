// Нижнее меню. Показываются только разделы, на которые есть право — остальных просто нет.
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { BOTTOM_NAV, isAllowed } from '../navigation'
import Icon from './Icon'

// Пункт подсвечен на своём экране; «Ещё» — и на экранах из «Ещё» (Гости, Поставщики…)
const SALE_PAGES = ['/sale', '/tables', '/menu']
const isActive = (path, pathname) => (path === '/' ? pathname === '/' : path === '/sale' ? SALE_PAGES.includes(pathname) : pathname === path)

export default function BottomNav() {
  const { t } = useI18n()
  const { can } = useAuth()
  const pathname = usePathname()
  const items = BOTTOM_NAV.filter((item) => isAllowed(item, can))

  return (
    <nav className="bottom-nav" style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}>
      {items.map((item) => (
        <Link key={item.path} href={item.path} className={isActive(item.path, pathname) ? 'active' : undefined}
          aria-current={isActive(item.path, pathname) ? 'page' : undefined}>
          <Icon name={item.icon} />
          <span>{t(item.label)}</span>
        </Link>
      ))}
    </nav>
  )
}
