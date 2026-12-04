'use client'
// Программа после входа: настройки, переводы, сообщения, вход и права.
// Экран без права просто не существует: такой адрес ведёт на Главную.
import { usePathname, useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import ClientOnly from '../../components/ClientOnly'
import Layout from '../../components/Layout'
import { AuthProvider, useAuth } from '../../hooks/useAuth'
import { DangerProvider } from '../../hooks/useDanger'
import { I18nProvider, useI18n } from '../../hooks/useI18n'
import { PrintProvider } from '../../hooks/usePrint'
import { SettingsProvider } from '../../hooks/useSettings'
import { ToastProvider } from '../../hooks/useToast'
import { isPathAllowed } from '../../navigation'
import AdminLayout from '../../screens/admin/AdminLayout'
import LandingPage from '../../screens/LandingPage'
import LoginPage from '../../screens/LoginPage'
import SignupPage from '../../screens/SignupPage'
import { api } from '../../services/api'
import SetupPage from '../../screens/SetupPage'

// Не вошли: на новом телефоне — сайт программы, а кто уже входил (или кого выкинуло) — сразу вход.
function Entry() {
  const { notice } = useAuth()
  const [view, setView] = useState(() => (localStorage.getItem('loggedInBefore') === '1' || (Boolean(notice) && notice !== 'not_authenticated') ? 'login' : 'landing'))
  const [info, setInfo] = useState(null) // цена, пробный срок, контакты — из настроек хозяина программы
  useEffect(() => {
    api.get('/public/info').then(setInfo).catch(() => {})
  }, [])
  const go = (next) => { setView(next); window.scrollTo(0, 0) }
  if (view === 'signup') return <SignupPage onBack={() => go('landing')} onLogin={() => go('login')} />
  if (view === 'login') return <LoginPage onBack={() => go('landing')} />
  return <LandingPage info={info} onLogin={() => go('login')} onSignup={() => go('signup')} />
}

function Gate({ children }) {
  const { t } = useI18n()
  const { loading, me, needsSetup, can } = useAuth()
  const pathname = usePathname()
  const router = useRouter()
  // Хозяин программы живёт в своей админке (/admin…), остальные — в чайхане (там /admin нет)
  const admin = Boolean(me?.platform_admin)
  const inAdmin = pathname.startsWith('/admin')
  const allowed = !me || (admin ? inAdmin : !inAdmin && isPathAllowed(pathname, can))

  useEffect(() => {
    if (!allowed) router.replace(admin ? '/admin' : '/')
  }, [allowed, admin, router])

  if (loading) return <p className="center muted">{t('common.loading')}</p>
  if (!me) return needsSetup ? <SetupPage /> : <Entry />
  if (!allowed) return null
  if (admin) return <AdminLayout>{children}</AdminLayout>
  return <PrintProvider><DangerProvider><Layout>{children}</Layout></DangerProvider></PrintProvider>
}

export default function CrmLayout({ children }) {
  return (
    <ClientOnly>
      <SettingsProvider>
        <I18nProvider>
          <ToastProvider>
            <AuthProvider>
              <Gate>{children}</Gate>
            </AuthProvider>
          </ToastProvider>
        </I18nProvider>
      </SettingsProvider>
    </ClientOnly>
  )
}
