// Способ оплаты: Наличные / Алиф / Душанбе Сити / Корти Милли / Другое
import { useI18n } from '../hooks/useI18n'

export const METHODS = ['cash', 'alif', 'dc', 'km', 'other']

export default function MethodPicker({ value, onChange, label }) {
  const { t } = useI18n()
  return (
    <div className="field">
      {label}
      <div className="method-grid" role="group" aria-label={label}>
        {METHODS.map((m) => (
          <button key={m} type="button" className={`chip ${value === m ? 'active' : ''}`}
            aria-pressed={value === m} onClick={() => onChange(m)}>
            {t(`methods.${m}`)}
          </button>
        ))}
      </div>
    </div>
  )
}

// Короткая метка способа оплаты в списках: Нал, Алиф, ДС, КМ
export function MethodBadge({ method }) {
  const { t } = useI18n()
  return <span className={`method-badge method-${method}`}>{t(`methods_short.${method}`)}</span>
}
