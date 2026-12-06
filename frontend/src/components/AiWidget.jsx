// AI-помощник: круглая кнопка в нижнем углу на всех экранах. Нажали — открывается чат.
// Отвечает на любые вопросы: про программу (по её инструкции, с кнопкой на нужный экран) и обычные —
// рецепты, советы, расчёты, перевод. Переписка живёт, пока открыта вкладка (sessionStorage).
import { useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { SCREEN_TITLES } from '../navigation'
import { api } from '../services/api'
import Icon from './Icon'

const STORE = 'aiChat'
const HIDDEN_ON = ['/kitchen', '/chat'] // экран повара и чат поддержки — кнопка мешала бы
const SUGGEST = {
  sales: ['ai.q_delete', 'ai.q_credit'],
  'money.create': ['ai.q_shift'],
  menu: ['ai.q_dish'],
  users: ['ai.q_user'],
}

export default function AiWidget() {
  const { t, lang } = useI18n()
  const { can } = useAuth()
  const errorText = useErrorText()
  const pathname = usePathname()
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState(() => JSON.parse(sessionStorage.getItem(STORE) || '[]'))
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [ai, setAi] = useState(null)
  const end = useRef(null)
  const input = useRef(null)

  useEffect(() => { if (open && ai === null) api.get('/helpbot/status').then((r) => setAi(r.ai)).catch(() => {}) }, [open, ai])
  useEffect(() => { sessionStorage.setItem(STORE, JSON.stringify(messages.slice(-30))) }, [messages])
  useEffect(() => {
    if (!open) return undefined
    end.current?.scrollIntoView({ block: 'end' })
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, messages, busy])
  useEffect(() => { setOpen(false) }, [pathname]) // перешли по кнопке «Открыть …» — чат закрываем

  if (HIDDEN_ON.includes(pathname)) return null

  const send = async (question) => {
    const q = question.trim()
    if (!q || busy) return
    const history = messages.slice(-6).map((m) => ({ role: m.role, text: m.text.slice(0, 2000) }))
    setMessages((list) => [...list, { role: 'user', text: q }])
    setText('')
    setBusy(true)
    try {
      const r = await api.post('/helpbot/ask', { question: q, lang, history })
      setMessages((list) => [...list, { role: 'assistant', text: r.answer, links: r.links }])
    } catch (err) {
      setMessages((list) => [...list, { role: 'assistant', text: errorText(err), error: true }])
    } finally {
      setBusy(false)
      input.current?.focus()
    }
  }

  const suggestions = [...new Set(Object.entries(SUGGEST).filter(([p]) => can(p)).flatMap(([, keys]) => keys))].slice(0, 3)

  return (
    <>
      {!open && (
        <button type="button" className="ai-fab" aria-label={t('ai.open')} onClick={() => setOpen(true)}>
          <Icon name="assistant" size={26} />
          <span className="ai-fab-label">AI</span>
        </button>
      )}
      {open && (
        <div className="ai-panel" role="dialog" aria-label={t('ai.title')}>
          <div className="ai-head">
            <span className="ai-avatar" aria-hidden="true">AI</span>
            <div className="grow">
              <strong>{t('ai.title')}</strong>
              <span className="muted small block">{t(ai === false ? 'ai.offline' : 'ai.subtitle')}</span>
            </div>
            {messages.length > 0 && <button type="button" className="ai-clear" onClick={() => setMessages([])}>{t('ai.clear')}</button>}
            <button type="button" className="icon-button" aria-label={t('common.close')} onClick={() => setOpen(false)}>
              <Icon name="close" size={20} />
            </button>
          </div>

          <div className="ai-list" aria-live="polite">
            {messages.length === 0 && <p className="ai-bubble bot">{t('ai.hello')}</p>}
            {messages.map((m, i) => (
              <div key={i} className={`ai-bubble ${m.role === 'user' ? 'me' : 'bot'}${m.error ? ' error' : ''}`}>
                <p>{m.text}</p>
                {m.links?.length > 0 && (
                  <div className="ai-links">
                    {m.links.map((path) => (
                      <Link key={path} href={path} className="ai-link">
                        {t('ai.go', { name: t(SCREEN_TITLES[path]?.title ?? 'nav.home') })}
                        <Icon name="chevron" size={16} />
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {busy && <p className="ai-bubble bot muted">{t('ai.thinking')}</p>}
            {messages.length === 0 && suggestions.length > 0 && (
              <div className="ai-suggest">
                {suggestions.map((key) => <button key={key} type="button" className="chip" onClick={() => send(t(key))}>{t(key)}</button>)}
              </div>
            )}
            <div ref={end} />
          </div>

          <form className="ai-form" onSubmit={(e) => { e.preventDefault(); send(text) }}>
            <label className="grow">
              <span className="ai-sr">{t('ai.placeholder')}</span>
              <input ref={input} value={text} maxLength={1000} placeholder={t('ai.placeholder')} autoFocus
                onChange={(e) => setText(e.target.value)} />
            </label>
            <button type="submit" className="primary ai-send" disabled={busy || !text.trim()} aria-label={t('ai.send')}>
              <Icon name="send" size={20} />
            </button>
          </form>
        </div>
      )}
    </>
  )
}
