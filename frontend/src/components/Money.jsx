// Сумма денег: шрифт Unbounded, «•••» если суммы скрыты кнопкой 👁.
import { useI18n } from '../hooks/useI18n'
import { useSettings } from '../hooks/useSettings'
import { formatDirams } from '../services/format'

export default function Money({ dirams, sign = false, tone, currency = true, className = '' }) {
  const { t } = useI18n()
  const { amountsHidden } = useSettings()
  const plus = sign && dirams > 0 ? '+' : ''
  const text = amountsHidden ? '•••' : `${plus}${formatDirams(dirams)}`
  const toneClass = tone ? `tone-${tone}` : ''
  return (
    <span className={`num ${toneClass} ${className}`}>
      {text}
      {currency && ` ${t('common.som')}`}
    </span>
  )
}
