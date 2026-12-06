// Общий вид после входа: шапка, экран, нижнее меню.
import { useEffect } from 'react'
import { usePathname, useRouter } from 'next/navigation'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { isPathAllowed, SCREEN_TITLES } from '../navigation'
import AiWidget from './AiWidget'
import BottomNav from './BottomNav'
import Header from './Header'
import Sidebar from './Sidebar'
import VerificationPage from '../screens/VerificationPage'

export default function Layout({ children }) {
  const { refresh, can, me } = useAuth()
  const { t } = useI18n()
  const pathname = usePathname()
  const router = useRouter()
  const screen = SCREEN_TITLES[pathname] ?? SCREEN_TITLES['/']
  // Повар (есть «Экран кухни», но нет кассы, денег, отчётов и сотрудников) сразу попадает на кухню
  const cookOnly = can('kitchen') && !['sales', 'money.create', 'money.view_all', 'reports', 'users'].some(can)
  const toKitchen = cookOnly && pathname === '/'

  useEffect(() => {
    if (toKitchen) router.replace('/kitchen')
  }, [toKitchen, router])

  // При переходе между экранами проверяем, не изменились ли права, и прокручиваем наверх.
  useEffect(() => {
    refresh()
    window.scrollTo(0, 0)
  }, [pathname, refresh])

  // Чайхану ещё не подтвердил администратор программы: только «Подтверждение» и чат
  const pending = me?.tenant?.verify_status && me.tenant.verify_status !== 'approved'
  if (pending) {
    const chat = pathname === '/chat'
    return (
      <div className="app app-verify">
        <Header title={chat ? 'chat.title' : 'verify.screen'} back={chat ? '/' : undefined} />
        <main className={`content page-${chat ? 'chat' : 'verify'}`}>{chat ? children : <VerificationPage />}</main>
      </div>
    )
  }

  return (
    <div className="app">
      {me?.support_by && (
        <div className="support-bar" role="status">
          <span className="grow">🛟 {t('support.bar', { name: me.tenant.name })}</span>
          <button type="button" onClick={() => api.post('/auth/support-exit', {}).then(() => window.location.assign('/admin')).catch(() => window.location.assign('/'))}>
            ← {t('support.exit')}
          </button>
        </div>
      )}
      <Sidebar />
      <Header title={screen.title} back={screen.back && (isPathAllowed(screen.back, can) ? screen.back : '/more')} />
      <main className={`content page-${(pathname.split('/')[1] || 'home')}`}>
        {toKitchen ? null : children}
      </main>
      <BottomNav />
      <AiWidget />
    </div>
  )
}
