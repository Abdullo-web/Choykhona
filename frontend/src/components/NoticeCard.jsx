// Уведомление как пост: шапка «Поддержка · дата», большое фото, текст и кнопка-ссылка.
// Используется у чайханы, в предпросмотре и в списке отправленных в админке.
import { useState } from 'react'
import { useI18n } from '../hooks/useI18n'
import Icon from './Icon'

const when = (iso) => new Date(iso).toLocaleString('ru-RU', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
const host = (url) => { try { return new URL(url).hostname.replace(/^www\./, '') } catch { return url } }

export default function NoticeCard({ text, photo, link, createdAt, isNew = false, footer = null }) {
  const { t } = useI18n()
  const [zoom, setZoom] = useState(false)
  return (
    <article className={`card post${isNew ? ' post-new' : ''}`}>
      <header className="post-head">
        <span className="post-avatar"><Icon name="bell" size={16} /></span>
        <div className="grow">
          <strong>{t('chat.admin')}</strong>
          <div className="muted small">{createdAt ? when(createdAt) : t('notif.now')}</div>
        </div>
        {isNew && <span className="post-dot" aria-label={t('notif.new')} />}
      </header>
      {photo && (
        <button type="button" className="post-photo" onClick={() => setZoom(true)}>
          <img src={photo} alt="" />
        </button>
      )}
      {text && <p className="post-text">{text}</p>}
      {link && (
        <a className="post-link" href={link} target="_blank" rel="noreferrer noopener">
          <span className="grow">{t('notif.open_link')}<span className="post-host">{host(link)}</span></span>
          <Icon name="chevron" size={18} />
        </a>
      )}
      {footer}
      {zoom && (
        <button type="button" className="chat-zoom" onClick={() => setZoom(false)} aria-label={t('common.close')}>
          <img src={photo} alt="" />
        </button>
      )}
    </article>
  )
}
