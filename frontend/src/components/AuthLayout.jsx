// Фон экранов «Вход» и «Первый запуск»: светлый фон в точку, логотип, заголовок с маркером, переключатель языка.
import { useI18n } from '../hooks/useI18n'
import LangSwitch from './LangSwitch'
import Logo from './Logo'

export default function AuthLayout({ children, onBack }) {
  const { t } = useI18n()
  return (
    <div className="auth-screen">
      <div className="auth-top">
        {onBack ? <button type="button" className="auth-back" onClick={onBack}>{t('landing.back')}</button> : <span />}
        <LangSwitch />
      </div>
      <div className="auth-brand">
        <Logo size={72} />
        <h1><span className="mark">{t('app.title')}</span></h1>
      </div>
      {children}
    </div>
  )
}
