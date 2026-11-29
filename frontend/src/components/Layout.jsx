// Общий вид после входа: шапка, экран, нижнее меню.
import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../hooks/useAuth'
import { isPathAllowed, SCREEN_TITLES } from '../navigation'
import BottomNav from './BottomNav'
import Header from './Header'

export default function Layout() {
  const { refresh, can } = useAuth()
  const { pathname } = useLocation()
  const screen = SCREEN_TITLES[pathname] ?? SCREEN_TITLES['/']

  // При переходе между экранами проверяем, не изменились ли права, и прокручиваем наверх.
  useEffect(() => {
    refresh()
    window.scrollTo(0, 0)
  }, [pathname, refresh])

  return (
    <div className="app">
      <Header title={screen.title} back={screen.back && (isPathAllowed(screen.back, can) ? screen.back : '/more')} />
      <main className="content">
        <Outlet />
      </main>
      <BottomNav />
    </div>
  )
}
