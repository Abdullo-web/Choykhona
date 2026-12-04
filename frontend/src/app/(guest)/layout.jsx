'use client'
// Страницы для гостя — без входа в программу и без её меню: только переводы.
import ClientOnly from '../../components/ClientOnly'
import { I18nProvider } from '../../hooks/useI18n'

export default function GuestLayout({ children }) {
  return (
    <ClientOnly>
      <I18nProvider>{children}</I18nProvider>
    </ClientOnly>
  )
}
