// Маршруты сайта. Экран без права просто не существует: такой адрес ведёт на Главную.
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { useAuth } from './hooks/useAuth'
import { useI18n } from './hooks/useI18n'
import { BOTTOM_NAV, isAllowed, MORE_MENU } from './navigation'
import AssistantPage from './pages/AssistantPage'
import CategoriesPage from './pages/CategoriesPage'
import HomePage from './pages/HomePage'
import JournalPage from './pages/JournalPage'
import GuestsPage from './pages/GuestsPage'
import LoginPage from './pages/LoginPage'
import LoyaltyPage from './pages/LoyaltyPage'
import MenuPage from './pages/MenuPage'
import MoneyPage from './pages/MoneyPage'
import MorePage from './pages/MorePage'
import PasswordPage from './pages/PasswordPage'
import ReportsPage from './pages/ReportsPage'
import SalePage from './pages/SalePage'
import SetupPage from './pages/SetupPage'
import SoonPage from './pages/SoonPage'
import StockPage from './pages/StockPage'
import SuppliersPage from './pages/SuppliersPage'
import UsersPage from './pages/UsersPage'

// Готовые экраны. Остальные разделы из navigation.js пока показывают заглушку.
const READY = {
  '/money': <MoneyPage />,
  '/categories': <CategoriesPage />,
  '/stock': <StockPage />,
  '/suppliers': <SuppliersPage />,
  '/menu': <MenuPage />,
  '/sale': <SalePage />,
  '/guests': <GuestsPage />,
  '/loyalty': <LoyaltyPage />,
  '/reports': <ReportsPage />,
  '/assistant': <AssistantPage />,
  '/users': <UsersPage />,
  '/journal': <JournalPage />,
  '/password': <PasswordPage />,
}

export default function App() {
  const { t } = useI18n()
  const { loading, me, needsSetup, can } = useAuth()

  if (loading) return <p className="center muted">{t('common.loading')}</p>
  if (!me) return needsSetup ? <SetupPage /> : <LoginPage />

  const sections = [...BOTTOM_NAV, ...MORE_MENU].filter(
    (item) => item.path !== '/' && item.path !== '/more' && isAllowed(item, can),
  )

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="more" element={<MorePage />} />
        {sections.map((item) => (
          <Route key={item.path} path={item.path.slice(1)}
            element={READY[item.path] ?? <SoonPage icon={item.icon} stage={item.stage} />} />
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
