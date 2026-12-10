// Все разделы программы в одном месте: адрес, название, значок и права.
// any: [...] — раздел виден, если есть ХОТЯ БЫ ОДНО из прав. Пусто — виден всем.
// unless: [...] — пункт скрыт, если есть любое из этих прав (у кого есть «Продажа», меню открывают оттуда).
// Каждому адресу соответствует папка в src/app/(crm): /sale → src/app/(crm)/sale/page.jsx

export const BOTTOM_NAV = [
  { path: '/', icon: 'home', label: 'nav.home', any: [] },
  { path: '/sale', icon: 'sale', label: 'nav.sale', any: ['sales'] },
  { path: '/money', icon: 'money', label: 'nav.money', any: ['money.create', 'money.view_all'] },
  {
    path: '/stock', icon: 'stock', label: 'nav.stock',
    any: ['stock.move', 'stock.prices', 'stock.delete', 'products.create', 'products.edit', 'products.delete'],
  },
  { path: '/reports', icon: 'reports', label: 'nav.reports', any: ['reports'] },
  { path: '/more', icon: 'more', label: 'nav.more', any: [] },
]

// Пункты раздела «Ещё». rare — нужны редко: в боковом меню свёрнуты в «Другое», в «Ещё» — ниже, отдельным списком
export const MORE_MENU = [
  { path: '/chat', icon: 'chat', label: 'chat.support', any: ['users'] },
  { path: '/guests', icon: 'guests', label: 'more.guests', any: ['guest_debts'] },
  { path: '/suppliers', icon: 'suppliers', label: 'more.suppliers', any: ['suppliers'] },
  { rare: true, path: '/loyalty', icon: 'gift', label: 'more.loyalty', any: ['loyalty'] },
  { path: '/menu', icon: 'menu', label: 'more.menu', any: ['menu'], unless: ['sales'] },
  { path: '/tables', icon: 'menu', label: 'tables.title', any: ['sales'], unless: ['sales'] }, // открывается из «Продажи»
  { rare: true, path: '/kitchen', icon: 'pot', label: 'kitchen.title', any: ['kitchen'] },
  { rare: true, path: '/kazan', icon: 'pot', label: 'kazan.title', any: ['stock.move', 'reports', 'stock.prices'] },
  { rare: true, path: '/assistant', icon: 'assistant', label: 'more.assistant', any: ['stock.move', 'reports', 'stock.prices'] },
  { path: '/users', icon: 'users', label: 'more.users', any: ['users'] },
  { path: '/payroll', icon: 'money', label: 'more.payroll', any: ['users'] },
  { rare: true, path: '/categories', icon: 'categories', label: 'more.categories', any: ['categories'] },
  { rare: true, path: '/journal', icon: 'journal', label: 'more.journal', any: ['journal'] },
  { rare: true, path: '/help', icon: 'info', label: 'help.title', any: [] },
  { rare: true, path: '/password', icon: 'key', label: 'more.password', any: [] },
]

// Заголовки экранов в шапке и куда ведёт стрелка «назад»
export const SCREEN_TITLES = {
  '/': { title: 'app.title' },
  '/sale': { title: 'nav.sale' },
  '/money': { title: 'nav.money' },
  '/stock': { title: 'nav.stock' },
  '/reports': { title: 'nav.reports' },
  '/more': { title: 'nav.more' },
  '/notifications': { title: 'more.notifications', back: '/' },
  '/chat': { title: 'chat.title', back: '/more' },
  '/admin/notices': { title: 'admin.nav_notices' },
  '/guests': { title: 'more.guests', back: '/more' },
  '/suppliers': { title: 'short.suppliers', back: '/more' },
  '/loyalty': { title: 'more.loyalty', back: '/more' },
  '/menu': { title: 'more.menu', back: '/sale' },
  '/tables': { title: 'tables.title' },
  '/kitchen': { title: 'kitchen.title', back: '/more' },
  '/kazan': { title: 'kazan.title', back: '/more' },
  '/assistant': { title: 'more.assistant', back: '/' },
  '/users': { title: 'short.users', back: '/more' },
  '/payroll': { title: 'payroll.title', back: '/more' },
  '/categories': { title: 'short.categories', back: '/more' },
  '/journal': { title: 'more.journal', back: '/more' },
  '/password': { title: 'more.password', back: '/more' },
  '/help': { title: 'help.title', back: '/more' },
}

// Мало пунктов (повар, кассир) — «Другое» не сворачиваем, всё на виду
export const RARE_COLLAPSE_FROM = 9

export const isAllowed = (item, can) => item.any.length === 0 || item.any.some(can)

// Пункт меню «Ещё» показываем, если он разрешён и не открывается из другого места
export const isShownInMore = (item, can) => isAllowed(item, can) && !(item.unless ?? []).some(can)

// Можно ли открыть этот адрес (для стрелки «назад»)
export const isPathAllowed = (path, can) => {
  const item = [...BOTTOM_NAV, ...MORE_MENU].find((i) => i.path === path)
  return !item || isAllowed(item, can)
}
