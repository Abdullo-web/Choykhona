// Нижнее меню. Показываются только разделы, на которые есть право — остальных просто нет.
import { NavLink } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { BOTTOM_NAV, isAllowed } from '../navigation'
import Icon from './Icon'

export default function BottomNav() {
  const { t } = useI18n()
  const { can } = useAuth()
  const items = BOTTOM_NAV.filter((item) => isAllowed(item, can))

  return (
    <nav className="bottom-nav" style={{ gridTemplateColumns: `repeat(${items.length}, minmax(0, 1fr))` }}>
      {items.map((item) => (
        <NavLink key={item.path} to={item.path} end={item.path === '/'}>
          <Icon name={item.icon} />
          <span>{t(item.label)}</span>
        </NavLink>
      ))}
    </nav>
  )
}
