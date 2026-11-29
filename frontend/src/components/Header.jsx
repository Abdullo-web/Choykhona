// Шапка: кобальт с узором хлопка и золотой линией. Логотип или «назад», название, 👁, RU/TJ.
import { Link } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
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

  return (
    <header className="header">
      <div className="header-row">
        {back ? (
          <Link to={back} className="header-icon" aria-label={t('common.back')}>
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
        <LangSwitch />
      </div>
    </header>
  )
}
