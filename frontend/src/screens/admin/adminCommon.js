// Общее для экранов админки: понятный статус подписки, строка «до какого числа работает», ссылки на звонок / WhatsApp.
import { formatDirams } from '../../services/format'

export const dmy = (iso) => (iso ? iso.split('-').reverse().join('.') : '')

// Короткая метка: «Бесплатный период», «Оплачено», «Скоро закончится», «Закончилась», «Отключена», «Без срока»
export const statusText = (t, row) => t(`admin.label_${row.status}`)

// Одна строка простыми словами: до какого числа работает и сколько осталось
export function termText(t, row) {
  if (row.status === 'off') return t('admin.term_off')
  if (row.paid_until == null) return t('admin.term_unlimited')
  if (row.days_left < 0) return t('admin.term_expired', { date: dmy(row.paid_until), n: -row.days_left })
  return t('admin.term_until', { date: dmy(row.paid_until), n: row.days_left })
}

export const paidText = (t, row) => (row.paid_total > 0
  ? t('admin.paid_sum', { sum: formatDirams(row.paid_total) })
  : t('admin.paid_none'))

// Что будет после оплаты на N месяцев (как на сервере: от конца оплаченного срока или от вчера, если уже закончилась)
export function afterMonths(paidUntil, months) {
  const today = new Date()
  const yesterday = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 1)
  let start = yesterday
  if (paidUntil) {
    const [y, m, d] = paidUntil.split('-').map(Number)
    const paid = new Date(y, m - 1, d)
    if (paid > start) start = paid
  }
  const target = new Date(start.getFullYear(), start.getMonth() + months, 1)
  const last = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate()
  target.setDate(Math.min(start.getDate(), last))
  const two = (n) => String(n).padStart(2, '0')
  return `${two(target.getDate())}.${two(target.getMonth() + 1)}.${target.getFullYear()}`
}

export const STATUS_TONE = { off: 'off', unlimited: 'ok', expired: 'bad', soon: 'warn', trial: 'trial', paid: 'ok' }
export const digits = (phone) => (phone || '').replace(/[^\d+]/g, '')
export const waLink = (phone) => `https://wa.me/${digits(phone).replace('+', '')}`
