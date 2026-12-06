// Корень сайта (Next.js): язык страницы, значки, шрифты и все стили.
// Шрифты лежат внутри проекта (в чайхане может не быть интернета).
// Inter — весь текст и цифры (есть все таджикские буквы: Ӣ Ӯ Ҳ Ҷ Қ Ғ).
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/inter/700.css'
import '@fontsource/inter/800.css'
import '../styles/01-theme.css'
import '../styles/02-base.css'
import '../styles/03-layout.css'
import '../styles/04-lists.css'
import '../styles/05-forms.css'
import '../styles/06-auth.css'
import '../styles/07-sheet-toast.css'
import '../styles/08-money.css'
import '../styles/09-stock.css'
import '../styles/10-suppliers.css'
import '../styles/11-menu.css'
import '../styles/12-sale.css'
import '../styles/13-home.css'
import '../styles/14-reports.css'
import '../styles/15-assistant-journal.css'
import '../styles/16-loyalty-card.css'
import '../styles/17-guest-page.css'
import '../styles/18-loyalty.css'
import '../styles/19-landing.css'
import '../styles/20-messages.css'
import '../styles/21-desktop.css'
import '../styles/22-kitchen.css'
import '../styles/23-ai.css'
import ServiceWorker from './ServiceWorker'

export const metadata = {
  title: 'Чайхана CRM',
  manifest: '/manifest.webmanifest',
  icons: { icon: '/favicon.svg', apple: '/apple-touch-icon.png' },
  appleWebApp: { capable: true, title: 'Чайхана', statusBarStyle: 'black-translucent' },
}

export const viewport = { width: 'device-width', initialScale: 1, viewportFit: 'cover', themeColor: '#f6f9f2' }

export default function RootLayout({ children }) {
  return (
    <html lang="ru">
      <body>
        {children}
        <ServiceWorker />
      </body>
    </html>
  )
}
