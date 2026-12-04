// «Помощь»: каждый видит инструкции только по своим разделам; владелец — все и «С чего начать».
import { useState } from 'react'
import Icon from '../components/Icon'
import { useAuth } from '../hooks/useAuth'
import { useI18n } from '../hooks/useI18n'
import { HELP } from '../i18n/help'

export default function HelpPage() {
  const { t, lang } = useI18n()
  const { me, can } = useAuth()
  const owner = me.user.role === 'owner'
  const items = HELP.filter((h) => (h.owner ? owner : !h.any || h.any.some(can)))
  const [open, setOpen] = useState(items[0]?.key)
  return (
    <section className="stack help-page">
      <p className="muted">{t(owner ? 'help.intro_owner' : 'help.intro')}</p>
      {items.map((h) => {
        const text = h[lang] ?? h.ru
        const isOpen = open === h.key
        return (
          <article key={h.key} className={`card help-card${isOpen ? ' open' : ''}`}>
            <button type="button" className="help-head" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : h.key)}>
              <span className="help-icon"><Icon name={h.icon} size={20} /></span>
              <strong className="grow">{text.title}</strong>
              <span className="day-group-arrow" aria-hidden="true">▾</span>
            </button>
            {isOpen && <ol className="help-steps">{text.steps.map((s) => <li key={s}>{s}</li>)}</ol>}
          </article>
        )
      })}
    </section>
  )
}
