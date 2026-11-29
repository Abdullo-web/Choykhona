// Все разделы программы в одном месте: адрес, название, значок и права.
// any: [...] — раздел виден, если есть ХОТЯ БЫ ОДНО из прав. Пусто — виден всем.
// unless: [...] — пункт скрыт, если есть любое из этих прав (у кого есть «Продажа», меню открывают оттуда).
// stage — на каком этапе раздел будет готов (пока не готов, показывается заглушка).

export const BOTTOM_NAV = [
  { path: '/', icon: 'home', label: 'nav.home', any: [] },
  { path: '/sale', icon: 'sale', label: 'nav.sale', any: ['sales'], stage: 8 },
  { path: '/money', icon: 'money', label: 'nav.money', any: ['money.create', 'money.view_all'], stage: 4 },
  {
    path: '/stock', icon: 'stock', label: 'nav.stock', stage: 5,
    any: ['stock.move', 'stock.prices', 'stock.delete', 'products.create', 'products.edit', 'products.delete'],
  },
  { path: '/reports', icon: 'reports', label: 'nav.reports', any: ['reports'], stage: 10 },
  { path: '/more', icon: 'more', label: 'nav.more', any: [] },
]

// Пункты раздела «Ещё»
export const MORE_MENU = [
  { path: '/guests', icon: 'guests', label: 'more.guests', any: ['guest_debts'], stage: 8 },
  { path: '/suppliers', icon: 'suppliers', label: 'more.suppliers', any: ['suppliers'], stage: 6 },
  { path: '/loyalty', icon: 'gift', label: 'more.loyalty', any: ['loyalty'] },
  { path: '/menu', icon: 'menu', label: 'more.menu', any: ['menu'], unless: ['sales'] },
  { path: '/assistant', icon: 'assistant', label: 'more.assistant', any: ['stock.move', 'reports', 'stock.prices'], stage: 11 },
  { path: '/users', icon: 'users', label: 'more.users', any: ['users'] },
  { path: '/categories', icon: 'categories', label: 'more.categories', any: ['categories'], stage: 4 },
  { path: '/journal', icon: 'journal', label: 'more.journal', any: ['journal'] },
  { path: '/password', icon: 'key', label: 'more.password', any: [] },
]

// Заголовки экранов в шапке и куда ведёт стрелка «назад»
export const SCREEN_TITLES = {
  '/': { title: 'app.title' },
  '/sale': { title: 'nav.sale' },
  '/money': { title: 'nav.money' },
  '/stock': { title: 'nav.stock' },
  '/reports': { title: 'nav.reports' },
  '/more': { title: 'nav.more' },
  '/guests': { title: 'more.guests', back: '/more' },
  '/suppliers': { title: 'short.suppliers', back: '/more' },
  '/loyalty': { title: 'more.loyalty', back: '/more' },
  '/menu': { title: 'more.menu', back: '/sale' },
  '/assistant': { title: 'more.assistant', back: '/' },
  '/users': { title: 'short.users', back: '/more' },
  '/categories': { title: 'short.categories', back: '/more' },
  '/journal': { title: 'more.journal', back: '/more' },
  '/password': { title: 'more.password', back: '/more' },
}

export const isAllowed = (item, can) => item.any.length === 0 || item.any.some(can)

// Пункт меню «Ещё» показываем, если он разрешён и не открывается из другого места
export const isShownInMore = (item, can) => isAllowed(item, can) && !(item.unless ?? []).some(can)

// Можно ли открыть этот адрес (для стрелки «назад»)
export const isPathAllowed = (path, can) => {
  const item = [...BOTTOM_NAV, ...MORE_MENU].find((i) => i.path === path)
  return !item || isAllowed(item, can)
}
