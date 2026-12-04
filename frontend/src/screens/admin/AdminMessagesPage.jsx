// Админка → «Чаты»: список чайхан как в мессенджере (последнее сообщение, время, сколько новых).
// Нажали — открылся чат с этой чайханой. Можно написать первым любой чайхане.
import { useEffect, useState } from 'react'
import ChatView from '../../components/ChatView'
import Icon from '../../components/Icon'
import { useErrorText, useI18n } from '../../hooks/useI18n'
import { api } from '../../services/api'

function shortTime(iso) {
  const d = new Date(iso)
  return d.toDateString() === new Date().toDateString()
    ? d.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' })
    : d.toLocaleDateString('ru-RU', { day: '2-digit', month: '2-digit' })
}

export default function AdminMessagesPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [threads, setThreads] = useState(null)
  const [tenants, setTenants] = useState([])
  const [open, setOpen] = useState(null) // { id, name }
  const [q, setQ] = useState('')
  const [error, setError] = useState(null)

  useEffect(() => {
    const load = () => api.get('/platform/messages').then(setThreads).catch(setError)
    load()
    const timer = setInterval(load, 15000)
    return () => clearInterval(timer)
  }, [open])
  useEffect(() => {
    api.get('/platform/tenants').then((list) => {
      setTenants(list)
      // «💬 Написать» в карточке чайханы — сразу открываем её чат
      const wanted = Number(sessionStorage.getItem('adminOpenChat'))
      sessionStorage.removeItem('adminOpenChat')
      const tn = list.find((x) => x.id === wanted)
      if (tn) setOpen({ id: tn.id, name: tn.name, note: [tn.city, tn.owner_login && `@${tn.owner_login}`].filter(Boolean).join(' · ') })
    }).catch(() => {})
  }, [])

  if (!threads) return error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>

  const needle = q.trim().toLowerCase()
  const withChat = new Set(threads.map((th) => th.tenant_id))
  const shown = threads.filter((th) => th.tenant_name.toLowerCase().includes(needle))
  // Чайханы, с которыми ещё не переписывались, — сразу в списке: нажал и пишешь, искать не нужно
  const others = tenants.filter((tn) => !tn.is_mine && !withChat.has(tn.id) && tn.name.toLowerCase().includes(needle))
  const note = (id) => {
    const tn = tenants.find((x) => x.id === id)
    return tn ? [tn.city, tn.owner_login && `@${tn.owner_login}`].filter(Boolean).join(' · ') : ''
  }

  return (
    <div className={`chat-split${open ? ' has-open' : ''}`}>
    <section className="stack chat-split-list">
      <label className="chat-search">
        <Icon name="search" size={18} />
        <input value={q} placeholder={t('chat.search')} onChange={(e) => setQ(e.target.value)} />
      </label>
      {shown.length === 0 && others.length === 0 && (
        <div className="card chat-empty"><Icon name="chat" size={34} /><p>{t(needle ? 'chat.not_found' : 'chat.no_threads')}</p></div>
      )}
      {(shown.length > 0 || others.length > 0) && (
        <div className="card chat-list">
          {shown.map((th) => (
            <button key={th.tenant_id} type="button" className={open?.id === th.tenant_id ? 'active' : undefined} onClick={() => setOpen({ id: th.tenant_id, name: th.tenant_name, note: note(th.tenant_id) })}>
              <span className="chat-avatar">{th.tenant_name.charAt(0).toUpperCase()}</span>
              <span className="chat-list-main">
                <span className="chat-list-top"><strong>{th.tenant_name}</strong><span className={th.unread ? 'chat-list-time new' : 'chat-list-time'}>{shortTime(th.last_at)}</span></span>
                <span className="chat-list-bottom">
                  <span className="chat-list-text">
                    {th.last_from_admin && `${t('chat.you')}: `}
                    {th.last_photo && '📷 '}
                    {th.last_text || (th.last_photo ? t('chat.photo') : '')}
                  </span>
                  {th.unread > 0 && <span className="chat-count">{th.unread}</span>}
                </span>
              </span>
            </button>
          ))}
          {others.map((tn) => (
            <button key={`t${tn.id}`} type="button" onClick={() => setOpen({ id: tn.id, name: tn.name, note: note(tn.id) })}>
              <span className="chat-avatar muted-avatar">{tn.name.charAt(0).toUpperCase()}</span>
              <span className="chat-list-main">
                <span className="chat-list-top"><strong>{tn.name}</strong></span>
                <span className="chat-list-bottom"><span className="chat-list-text">{t('chat.start')}</span></span>
              </span>
            </button>
          ))}
        </div>
      )}
    </section>
    <section className="stack-tight chat-split-chat">
      {open ? (
        <>
          <button type="button" className="back-link" onClick={() => setOpen(null)}>{t('chat.back')}</button>
          <ChatView key={open.id} url={`/platform/messages/${open.id}`} photoUrl={(mid) => `/platform/messages/${open.id}/photo/${mid}`}
            mineIsAdmin peerName={open.name} peerNote={open.note} />
        </>
      ) : (
        <div className="card chat-empty chat-pick"><Icon name="chat" size={40} /><p>{t('chat.pick')}</p></div>
      )}
    </section>
    </div>
  )
}
