// Строка долга: «Мы должны 1 650,00 сом.» / «Долга нет» / «Переплата 200,00 сом.»
import { useI18n } from '../hooks/useI18n'
import Money from './Money'

export default function SupplierDebt({ debt, className = '' }) {
  const { t } = useI18n()
  if (debt === 0) return <span className={`muted ${className}`}>{t('suppliers.no_debt')}</span>
  if (debt < 0) {
    return <span className={`tone-income ${className}`}>{t('suppliers.overpaid')} <Money dirams={-debt} /></span>
  }
  return <span className={`tone-expense ${className}`}>{t('suppliers.we_owe')} <Money dirams={debt} /></span>
}
