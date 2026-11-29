// Фон экранов «Вход» и «Первый запуск»: кобальт с узором хлопка, логотип, переключатель языка.
import { useI18n } from '../hooks/useI18n'
import LangSwitch from './LangSwitch'
import Logo from './Logo'

export default function AuthLayout({ children }) {
  const { t } = useI18n()
  return (
    <div className="auth-screen">
      <div className="auth-top">
        <LangSwitch />
      </div>
      <div className="auth-brand">
        <Logo size={76} />
        <h1>{t('app.title')}</h1>
        <span className="auth-line" />
      </div>
      {children}
    </div>
  )
}
