// Запуск сайта: шрифты, настройки, переводы, сообщения, вход и маршруты.
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
// Шрифты лежат внутри проекта (в чайхане может не быть интернета).
// Golos Text — весь текст (есть таджикские буквы), Unbounded — только цифры сумм.
import '@fontsource/golos-text/400.css'
import '@fontsource/golos-text/500.css'
import '@fontsource/golos-text/600.css'
import '@fontsource/golos-text/700.css'
import '@fontsource/unbounded/600.css'
import App from './App'
import './assets/styles.css'
import { AuthProvider } from './hooks/useAuth'
import { I18nProvider } from './hooks/useI18n'
import { SettingsProvider } from './hooks/useSettings'
import { ToastProvider } from './hooks/useToast'
import PublicApp, { isPublicPath } from './public/PublicApp'

// Карта гостя (/c/…, /join/…) — отдельная страница без входа и без меню программы
const guestPage = isPublicPath(window.location.pathname)

createRoot(document.getElementById('root')).render(
  guestPage ? (
    <StrictMode>
      <I18nProvider>
        <PublicApp />
      </I18nProvider>
    </StrictMode>
  ) : (
  <StrictMode>
    <SettingsProvider>
      <I18nProvider>
        <ToastProvider>
          <BrowserRouter>
            <AuthProvider>
              <App />
            </AuthProvider>
          </BrowserRouter>
        </ToastProvider>
      </I18nProvider>
    </SettingsProvider>
  </StrictMode>
  ),
)

// Установка на главный экран телефона (только в собранной версии, не в режиме разработки).
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js'))
}
