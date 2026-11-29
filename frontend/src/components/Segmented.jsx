// Переключатель «таблетка»: Светлая | Тёмная | Как на телефоне, Действия | Входы и т.п.
export default function Segmented({ options, value, onChange, label }) {
  return (
    <div className="segmented" role="group" aria-label={label}
      style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}>
      {options.map((option) => (
        <button key={option.value} type="button" aria-pressed={value === option.value}
          className={value === option.value ? 'active' : ''} onClick={() => onChange(option.value)}>
          {option.label}
        </button>
      ))}
    </div>
  )
}
