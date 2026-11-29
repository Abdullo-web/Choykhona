// Форматирование чисел как в чайхане: 10 199,08 сом. Деньги приходят с сервера в дирамах (1 сом. = 100 дирам).

const groupThousands = (digits) => digits.replace(/\B(?=(\d{3})+(?!\d))/g, ' ')

// 1019908 → «10 199,08»
export function formatDirams(dirams) {
  const sign = dirams < 0 ? '−' : ''
  const abs = Math.abs(Math.round(dirams))
  const whole = Math.floor(abs / 100)
  const cents = String(abs % 100).padStart(2, '0')
  return `${sign}${groupThousands(String(whole))},${cents}`
}

// Цена в меню коротко: 3000 → «30», 1850 → «18,50»
export function formatPrice(dirams) {
  const text = formatDirams(dirams)
  return text.endsWith(',00') ? text.slice(0, -3) : text
}

// Что ввели в поле суммы → дирамы. «1 950,5» → 195050. Округление обычное: 0,5 дирама → вверх.
// Считаем по строке, а не дробями, чтобы не было ошибок вроде 1,005 → 1,00. Пусто или ошибка → null.
export function parseMoney(text) {
  const clean = String(text).replace(/[\s ]/g, '').replace(',', '.')
  if (!/^\d+(\.\d*)?$/.test(clean)) return null
  const [whole, frac = ''] = clean.split('.')
  const digits = (frac + '000').slice(0, 3)
  let dirams = Number(whole) * 100 + Number(digits.slice(0, 2))
  if (Number(digits[2]) >= 5) dirams += 1
  return dirams
}

// Количество из поля: «2,5» → «2.5» (строкой, как ждёт сервер). Больше 3 знаков после запятой или ≤ 0 → null.
export function parseQty(text) {
  const clean = String(text).replace(/[\s\u00a0]/g, '').replace(',', '.')
  if (!/^\d+(\.\d{1,3})?$/.test(clean) || Number(clean) <= 0) return null
  return clean
}

// Дата в формате сервера: 2026-11-26 (по часам этого устройства)
export function isoDate(d) {
  const two = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`
}

// Дата и время одинаково для обоих языков: «26.11.2026 14:32»
export function formatDateTime(iso) {
  const d = new Date(iso)
  const two = (n) => String(n).padStart(2, '0')
  return `${two(d.getDate())}.${two(d.getMonth() + 1)}.${d.getFullYear()} ${two(d.getHours())}:${two(d.getMinutes())}`
}

// Количество: до 3 знаков после запятой, без лишних нулей. 0.150 → «0,15»
export function formatQty(value) {
  const rounded = Math.round(value * 1000) / 1000
  const [whole, frac] = String(Math.abs(rounded)).split('.')
  const sign = rounded < 0 ? '−' : ''
  return `${sign}${groupThousands(whole)}${frac ? `,${frac}` : ''}`
}
