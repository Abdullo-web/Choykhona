// Жёлтая плашка «Проверьте» над кнопкой сохранения
import { useI18n } from '../hooks/useI18n'

export default function CheckNote({ messages }) {
  const { t } = useI18n()
  if (!messages.length) return null
  return (
    <div className="note check-note" role="alert">
      <strong>⚠ {t('check.title')}</strong>
      <ul>{messages.map((m) => <li key={m}>{m}</li>)}</ul>
      <span className="small">{t('check.hint')}</span>
    </div>
  )
}
