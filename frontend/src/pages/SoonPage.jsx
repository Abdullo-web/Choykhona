// Временная страница для разделов, которые появятся на следующих этапах разработки.
import Icon from '../components/Icon'
import { useI18n } from '../hooks/useI18n'

export default function SoonPage({ icon, stage }) {
  const { t } = useI18n()
  return (
    <section className="card soon">
      <span className="soon-icon"><Icon name={icon} size={32} /></span>
      <p>{t('soon.text', { stage })}</p>
    </section>
  )
}
