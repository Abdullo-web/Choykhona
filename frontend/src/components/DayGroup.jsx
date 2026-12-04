// Свёрнутый день для длинных списков: «Сегодня, четверг 3 декабря · 54 записи · +3 250 ▾».
// Сегодняшний день раскрыт сразу, остальные — по нажатию.
import { useState } from 'react'
import { useI18n } from '../hooks/useI18n'

export function dayTitle(iso, t, formatDay) {
  const [y, m, d] = iso.split('-').map(Number)
  const day = new Date(y, m - 1, d)
  const today = new Date()
  const yesterday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1)
  const label = formatDay(day)
  if (day.toDateString() === today.toDateString()) return `${t('chat.today')}, ${label}`
  if (day.toDateString() === yesterday.toDateString()) return `${t('chat.yesterday')}, ${label}`
  return label
}

export default function DayGroup({ date, summary, right, defaultOpen = false, children }) {
  const { t, formatDay } = useI18n()
  const [open, setOpen] = useState(defaultOpen)
  return (
    <section className={`card list day-group${open ? ' open' : ''}`}>
      <button type="button" className="day-group-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="grow">
          <strong className="day-group-title">{dayTitle(date, t, formatDay)}</strong>
          {summary && <span className="muted small block">{summary}</span>}
        </span>
        {right}
        <span className="day-group-arrow" aria-hidden="true">▾</span>
      </button>
      {open && <div className="day-group-body">{children}</div>}
    </section>
  )
}

// Строка, которая раскрывается по нажатию (внутри — подробности)
export function Expand({ head, children }) {
  const [open, setOpen] = useState(false)
  return (
    <div className={`expand${open ? ' open' : ''}`}>
      <button type="button" className="list-row" aria-expanded={open} onClick={() => setOpen(!open)}>
        {head}
        <span className="day-group-arrow" aria-hidden="true">▾</span>
      </button>
      {open && <div className="expand-body">{children}</div>}
    </div>
  )
}
