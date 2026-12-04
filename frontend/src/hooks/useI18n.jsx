// Переводы RU / TJ. Выбранный язык запоминается в браузере.
// Даты пишем сами: браузеры не знают таджикских названий дней и месяцев.
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import ru from '../i18n/ru.json'
import tj from '../i18n/tj.json'

const DICTIONARIES = { ru, tj }
const I18nContext = createContext(null)

// Ищет текст по ключу «users.delete_confirm». Ключи прав сами содержат точку
// («perms.money.create»), поэтому если части пути нет — пробуем остаток ключа целиком.
function lookup(dict, key) {
  const parts = key.split('.')
  let node = dict
  for (let i = 0; i < parts.length; i += 1) {
    if (node == null || typeof node !== 'object') return undefined
    if (parts[i] in node) {
      node = node[parts[i]]
    } else {
      return node[parts.slice(i).join('.')]
    }
  }
  return node
}

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(() => (typeof window === 'undefined' ? 'ru' : localStorage.getItem('lang') || 'ru'))

  useEffect(() => {
    localStorage.setItem('lang', lang)
    document.documentElement.lang = lang === 'tj' ? 'tg' : 'ru'
  }, [lang])

  // t('users.delete_confirm', { name: 'Али' }) → текст с подставленным именем
  const t = useCallback(
    (key, vars = {}) => {
      const text = lookup(DICTIONARIES[lang], key) ?? lookup(ru, key) ?? key
      return String(text).replace(/\{(\w+)\}/g, (_, name) => vars[name] ?? '')
    },
    [lang],
  )

  // «четверг, 26 ноября» / «панҷшанбе, 26 ноябр»
  const formatDay = useCallback(
    (date) => {
      const { weekdays, months } = DICTIONARIES[lang].dates
      return `${weekdays[date.getDay()]}, ${date.getDate()} ${months[date.getMonth()]}`
    },
    [lang],
  )

  // Название на выбранном языке (категории, товары, блюда хранятся на двух языках)
  const localName = useCallback((item) => (lang === 'tj' && item.name_tj) || item.name_ru, [lang])

  return <I18nContext.Provider value={{ lang, setLang, t, formatDay, localName }}>{children}</I18nContext.Provider>
}

export const useI18n = () => useContext(I18nContext)

// Текст ошибки сервера по её коду
export function useErrorText() {
  const { t } = useI18n()
  return (error) => {
    if (!error) return ''
    if (error instanceof TypeError) return t('errors.network') // fetch не смог достучаться
    const key = `errors.${error.code}`
    const text = t(key)
    return text === key ? t('errors.error') : text
  }
}
