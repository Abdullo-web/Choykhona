// Шапка: кобальт с узором хлопка и золотой линией. Логотип или «назад», название, 👁, RU/TJ.
import Link from 'next/link'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { useUnread } from '../hooks/useUnread'
import { useSettings } from '../hooks/useSettings'
import Icon from './Icon'
import LangSwitch from './LangSwitch'
import Logo from './Logo'

export default function Header({ title, back }) {
  const { t } = useI18n()
  const { can } = useAuth()
  const { amountsHidden, toggleAmounts } = useSettings()
  // Кнопку 👁 видят только те, кто видит итоги.
  const showEye = can('money.view_all') || can('reports')
  const canMessages = can('users')
  const unread = useUnread('/notifications/unread')
  const bells = unread.notices + unread.chat + (unread.reminders ?? 0)

  return (
    <header className="header">
      <div className="header-row">
        {back ? (
          <Link href={back} className="header-icon" aria-label={t('common.back')}>
            <Icon name="back" />
          </Link>
        ) : (
          <Logo size={32} />
        )}
        <div className="header-title">{t(title)}</div>
        {showEye && (
          <button type="button" className="header-icon bordered" onClick={toggleAmounts}
            aria-label={amountsHidden ? t('header.show_amounts') : t('header.hide_amounts')} aria-pressed={amountsHidden}>
            <Icon name={amountsHidden ? 'eyeOff' : 'eye'} />
          </button>
        )}
        {(canMessages || bells > 0) && (
          <Link href={unread.chat > 0 && unread.notices === 0 && !unread.reminders ? '/chat' : '/notifications'} className="header-icon bordered header-bell"
            aria-label={bells > 0 ? `${t('more.notifications')}: ${bells}` : t('more.notifications')}>
            <Icon name="bell" />
            {bells > 0 && <span className="nav-badge">{bells > 99 ? '99+' : bells}</span>}
          </Link>
        )}
        <LangSwitch />
      </div>
    </header>
  )
}
