'use client'
// Показывает содержимое только в браузере. Next.js заранее собирает страницы без браузера,
// а программе нужны настройки телефона (язык, тема) и вход — их знает только браузер.
import { useEffect, useState } from 'react'

export default function ClientOnly({ children }) {
  const [ready, setReady] = useState(false)
  useEffect(() => setReady(true), [])
  return ready ? children : null
}
