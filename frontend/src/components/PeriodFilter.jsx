// Фильтр периода: Сегодня / 7 дней / Этот месяц / Прошлый месяц / свои даты «с — по».
// Хранит { preset, from, to } — даты в формате 2026-11-26.
import { useI18n } from '../hooks/useI18n'
import { isoDate } from '../services/format'

const PRESETS = ['today', 'week', 'month', 'last_month', 'custom']

export function periodFor(preset) {
  const today = new Date()
  let from = new Date(today)
  let to = new Date(today)
  if (preset === 'week') from.setDate(today.getDate() - 6)
  if (preset === 'month') from = new Date(today.getFullYear(), today.getMonth(), 1)
  if (preset === 'last_month') {
    from = new Date(today.getFullYear(), today.getMonth() - 1, 1)
    to = new Date(today.getFullYear(), today.getMonth(), 0)
  }
  return { preset, from: isoDate(from), to: isoDate(to) }
}

export default function PeriodFilter({ value, onChange, presets = PRESETS }) {
  const { t } = useI18n()
  const pick = (preset) => onChange(preset === 'custom' ? { ...value, preset } : periodFor(preset))
  const setDate = (field) => (e) => e.target.value && onChange({ ...value, [field]: e.target.value })

  return (
    <div className="stack-tight">
      <div className="chips">
        {presets.map((p) => (
          <button key={p} type="button" className={`chip ${value.preset === p ? 'active' : ''}`}
            aria-pressed={value.preset === p} onClick={() => pick(p)}>
            {t(`period.${p}`)}
          </button>
        ))}
      </div>
      {value.preset === 'custom' && (
        <div className="grid-2">
          <label className="field inline">
            {t('period.from')}
            <input type="date" value={value.from} max={value.to} onChange={setDate('from')} />
          </label>
          <label className="field inline">
            {t('period.to')}
            <input type="date" value={value.to} min={value.from} onChange={setDate('to')} />
          </label>
        </div>
      )}
    </div>
  )
}
