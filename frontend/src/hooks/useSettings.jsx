// Настройки этого телефона: тема (светлая / тёмная / как на телефоне) и «скрыть суммы» 👁.
// Хранятся в браузере, у каждого устройства свои.
import { createContext, useContext, useEffect, useState } from 'react'

const SettingsContext = createContext(null)
const THEME_COLORS = { light: '#1b3a8c', dark: '#111c4e' }

function systemTheme() {
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function SettingsProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'light') // light | dark | system
  const [amountsHidden, setAmountsHidden] = useState(() => sessionStorage.getItem('amountsHidden') === '1')
  const [system, setSystem] = useState(systemTheme)

  // Следим за темой телефона, если выбрано «Как на телефоне».
  useEffect(() => {
    const media = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = () => setSystem(systemTheme())
    media.addEventListener('change', onChange)
    return () => media.removeEventListener('change', onChange)
  }, [])

  const applied = theme === 'system' ? system : theme

  useEffect(() => {
    localStorage.setItem('theme', theme)
    document.documentElement.dataset.theme = applied
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', THEME_COLORS[applied])
  }, [theme, applied])

  useEffect(() => {
    sessionStorage.setItem('amountsHidden', amountsHidden ? '1' : '0')
  }, [amountsHidden])

  const value = {
    theme,
    setTheme,
    amountsHidden,
    toggleAmounts: () => setAmountsHidden((h) => !h),
  }
  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>
}

export const useSettings = () => useContext(SettingsContext)
