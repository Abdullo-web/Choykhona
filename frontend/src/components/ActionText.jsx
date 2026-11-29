// Понятный текст записи журнала действий (на выбранном языке) — из вида записи и её подробностей.
import { useI18n } from '../hooks/useI18n'
import Money from './Money'

export const ACTION_ICONS = {
  money_create: '💰', money_delete: '🗑', stock_move_create: '📦', stock_move_delete: '🗑',
  product_create: '➕', product_update: '✎', product_delete: '🗑', sale_create: '🍽', staff_lunch: '🍲', sale_delete: '🗑',
  dish_create: '➕', dish_update: '✎', dish_delete: '🗑', user_create: '👤', user_update: '👤', user_delete: '🗑',
  password_change: '🔑', supplier_create: '🤝', supplier_update: '🤝', supplier_payment: '💵', supplier_payment_delete: '🗑',
  guest_create: '🧾', guest_update: '🧾', guest_payment: '💵', guest_payment_delete: '🗑',
  category_create: '➕', category_update: '✎',
  loyalty_program_create: '🎴', loyalty_program_update: '🎴', loyalty_card_create: '🎴', loyalty_card_update: '🎴',
  loyalty_stamp: '🍵', loyalty_redeem: '🎁',
}

export default function ActionText({ action }) {
  const { t, lang } = useI18n()
  const d = action.data
  const pick = (ru, tj) => (lang === 'tj' && tj) || ru
  const m = (dirams) => <Money dirams={dirams} />
  const method = (key) => (key ? t(`methods.${key}`) : '')
  const unit = (u) => t(`units.${u}`)
  const author = d.author ? ` ${t('journal.a.of', { name: d.author })}` : ''

  switch (action.kind) {
    case 'money_create':
    case 'money_delete':
      return (
        <>
          {action.kind === 'money_delete' && `${t('journal.a.deleted')} `}
          {t(d.type === 'income' ? 'journal.a.income' : 'journal.a.expense')} «{pick(d.category_ru, d.category_tj)}» {m(d.amount)} · {method(d.method)}
          {d.comment && ` · ${d.comment}`}{author}
        </>
      )
    case 'stock_move_create':
    case 'stock_move_delete':
      return (
        <>
          {action.kind === 'stock_move_delete' && `${t('journal.a.deleted')} `}
          {t(`stock.type_${d.type}`).toLowerCase()}: {pick(d.product_ru, d.product_tj)} {String(d.qty).replace('.', ',')} {unit(d.unit)}
          {d.supplier && ` · ${d.supplier}`}
          {d.debt > 0 && <> · {t('journal.a.on_credit')} {m(d.debt)}</>}
          {d.comment && ` · ${d.comment}`}{author}
        </>
      )
    case 'product_create': return <>{t('journal.a.product_new')} {pick(d.name_ru, d.name_tj)}</>
    case 'product_update': return <>{t('journal.a.product_edit')} {pick(d.name_ru, d.name_tj)}</>
    case 'product_delete':
      return <>{t('journal.a.product_delete')} {pick(d.name_ru, d.name_tj)}{d.result === 'hidden' && ` (${t('journal.a.hidden')})`}</>
    case 'sale_create':
      return (
        <>
          {t('journal.a.sold')} {pick(d.lines_ru, d.lines_tj)} · {d.kind === 'credit' ? `${t('sale.credit')} · ${d.guest}` : method(d.method)} · {m(d.total)}
          {d.card && ` · 🎴 ${d.card}${d.stamps ? ` +${String(d.stamps).replace('.', ',')}` : ''}`}
        </>
      )
    case 'loyalty_program_create':
    case 'loyalty_program_update':
      return (
        <>
          {t(action.kind === 'loyalty_program_create' ? 'journal.a.loyalty_new' : 'journal.a.loyalty_edit')} «{pick(d.name_ru, d.name_tj)}» · {d.stamps} → {pick(d.reward_ru, d.reward_tj)}
          {d.active === false && ` (${t('journal.a.hidden')})`}
        </>
      )
    case 'loyalty_card_create': return <>{t('journal.a.loyalty_card')} «{pick(d.program_ru, d.program_tj)}»: {d.name}</>
    case 'loyalty_card_update': return <>{t('journal.a.loyalty_card_edit')} {d.name}{d.active === false && ` (${t('journal.a.hidden')})`}</>
    case 'loyalty_stamp':
      return <>{t(d.count > 0 ? 'journal.a.loyalty_stamp_add' : 'journal.a.loyalty_stamp_remove', { n: String(Math.abs(d.count)).replace('.', ',') })} {d.name}</>
    case 'loyalty_redeem': return <>{t('journal.a.loyalty_redeem')} {d.name}: {pick(d.reward_ru, d.reward_tj)}</>
    case 'staff_lunch': return <>{t('sale.staff_lunch')}: {pick(d.lines_ru, d.lines_tj)}</>
    case 'sale_delete': return <>{t('journal.a.sale_delete')} {pick(d.lines_ru, d.lines_tj)} · {m(d.total)}{author}</>
    case 'dish_create': return <>{t('journal.a.dish_new')} {pick(d.name_ru, d.name_tj)} · {m(d.price)}</>
    case 'dish_update': return <>{t('journal.a.dish_edit')} {pick(d.name_ru, d.name_tj)} · {m(d.price)}</>
    case 'dish_delete':
      return <>{t('journal.a.dish_delete')} {pick(d.name_ru, d.name_tj)}{d.result === 'hidden' && ` (${t('journal.a.hidden')})`}</>
    case 'user_create':
      return <>{t('journal.a.user_new')} {d.name} (@{d.login}) · {t(`roles.${d.role}`)} · {t('journal.a.perms', { n: d.permissions })}</>
    case 'user_update': return <>{t('journal.a.user_edit')} {d.name}: <UserChanges changes={d.changes} /></>
    case 'user_delete': return <>{t('journal.a.user_delete')} {d.name} (@{d.login})</>
    case 'password_change': return <>{t('journal.a.password')}</>
    case 'supplier_create': return <>{t('journal.a.supplier_new')} {d.name}</>
    case 'supplier_update': return <>{t('journal.a.supplier_edit')} {d.name}{d.hidden && ` (${t('journal.a.hidden')})`}</>
    case 'supplier_payment': return <>{t('journal.a.supplier_pay', { name: d.name })} {m(d.amount)} · {method(d.method)}</>
    case 'supplier_payment_delete': return <>{t('journal.a.supplier_pay_delete', { name: d.name })} {m(d.amount)}{author}</>
    case 'guest_create': return <>{t('journal.a.guest_new')} {d.name}</>
    case 'guest_update': return <>{t('journal.a.guest_edit')} {d.name}{d.hidden && ` (${t('journal.a.hidden')})`}</>
    case 'guest_payment': return <>{t('journal.a.guest_pay', { name: d.name })} {m(d.amount)} · {method(d.method)}</>
    case 'guest_payment_delete': return <>{t('journal.a.guest_pay_delete', { name: d.name })} {m(d.amount)}{author}</>
    case 'category_create': return <>{t('journal.a.category_new')} {pick(d.name_ru, d.name_tj)}</>
    case 'category_update':
      return <>{t('journal.a.category_edit')} {pick(d.name_ru, d.name_tj)}{d.hidden && ` (${t('journal.a.hidden')})`}</>
    default: return action.kind
  }
}

// «роль Помощник → Менеджер; права 4 → 3 (+ Журнал; − Добавлять товары); часы — → 08:00–22:00»
function UserChanges({ changes }) {
  const { t } = useI18n()
  const parts = []
  if (changes.role) parts.push(`${t('journal.a.role')} ${t(`roles.${changes.role[0]}`)} → ${t(`roles.${changes.role[1]}`)}`)
  if (changes.permissions) {
    const p = changes.permissions
    const added = p.added.map((k) => `+ ${t(`perms.${k}`)}`)
    const removed = p.removed.map((k) => `− ${t(`perms.${k}`)}`)
    parts.push(`${t('journal.a.perms_change')} ${p.count[0]} → ${p.count[1]} (${[...added, ...removed].join('; ')})`)
  }
  if (changes.shift) parts.push(`${t('journal.a.shift')} ${changes.shift[0] ?? '—'} → ${changes.shift[1] ?? '—'}`)
  if (changes.active) parts.push(t(changes.active[1] ? 'journal.a.access_on' : 'journal.a.access_off'))
  if (changes.name) parts.push(`${t('journal.a.name')} ${changes.name[0]} → ${changes.name[1]}`)
  if (changes.login) parts.push(`${t('journal.a.login')} ${changes.login[0]} → ${changes.login[1]}`)
  if (changes.password) parts.push(t('journal.a.new_password'))
  return parts.join('; ')
}
