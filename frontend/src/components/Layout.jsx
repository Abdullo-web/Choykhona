// Общий вид после входа: шапка, экран, нижнее меню.
import { useEffect } from 'react'
import { usePathname } from 'next/navigation'
import { useAuth } from '../hooks/useAuth'
import { isPathAllowed, SCREEN_TITLES } from '../navigation'
import BottomNav from './BottomNav'
import Header from './Header'
import Sidebar from './Sidebar'

export default function Layout({ children }) {
  const { refresh, can } = useAuth()
  const pathname = usePathname()
  const screen = SCREEN_TITLES[pathname] ?? SCREEN_TITLES['/']

  // При переходе между экранами проверяем, не изменились ли права, и прокручиваем наверх.
  useEffect(() => {
    refresh()
    window.scrollTo(0, 0)
  }, [pathname, refresh])

  return (
    <div className="app">
      <Sidebar />
      <Header title={screen.title} back={screen.back && (isPathAllowed(screen.back, can) ? screen.back : '/more')} />
      <main className={`content page-${(pathname.split('/')[1] || 'home')}`}>
        {children}
      </main>
      <BottomNav />
    </div>
  )
}
