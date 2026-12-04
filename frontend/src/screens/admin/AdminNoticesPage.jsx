// Админка → «Рассылка»: уведомление всем чайханам как пост — текст, фото, кнопка-ссылка (новость, реклама).
// Ниже — как это увидит чайхана, и что уже отправлено.
import { useEffect, useState } from 'react'
import Icon from '../../components/Icon'
import NoticeCard from '../../components/NoticeCard'
import { useErrorText, useI18n } from '../../hooks/useI18n'
import { useToast } from '../../hooks/useToast'
import { api } from '../../services/api'
import { compressPhoto } from '../../services/photo'

const BASE = process.env.NEXT_PUBLIC_API_URL || ''
const EMPTY = { text: '', photo: null, link: '' }

export default function AdminNoticesPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [sent, setSent] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const load = () => api.get('/platform/notices').then(setSent).catch(setError)
  useEffect(() => { load() }, [])

  const ready = Boolean(form.text.trim() || form.photo)
  const link = form.link.trim()
  const previewLink = link && (/^https?:\/\//i.test(link) ? link : `https://${link}`)

  const pick = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    try { setForm({ ...form, photo: await compressPhoto(file) }) } catch { setError({ code: 'photo_invalid' }) }
  }

  const send = async (e) => {
    e.preventDefault()
    if (!ready || busy) return
    setBusy(true)
    setError(null)
    try {
      const r = await api.post('/platform/notices', { text: form.text.trim(), photo: form.photo, link })
      toast(t('notif.broadcast_sent', { n: r.sent }))
      setForm(EMPTY)
      load()
    } catch (err) { setError(err) }
    setBusy(false)
  }

  return (
    <section className="stack">
      <form className="card stack-tight" onSubmit={send}>
        <h2>{t('notif.broadcast')}</h2>
        <p className="muted small">{t('notif.broadcast_hint')}</p>

        {form.photo ? (
          <div className="compose-photo">
            <img src={form.photo} alt="" />
            <button type="button" aria-label={t('common.cancel')} onClick={() => setForm({ ...form, photo: null })}><Icon name="close" size={16} /></button>
          </div>
        ) : (
          <label className="compose-drop">
            <input type="file" accept="image/*" hidden onChange={pick} />
            <Icon name="camera" size={26} />
            <span><strong>{t('notif.add_photo')}</strong><span className="muted small block">{t('notif.add_photo_hint')}</span></span>
          </label>
        )}

        <label className="field">{t('notif.text')}
          <textarea rows={4} maxLength={2000} value={form.text} placeholder={t('notif.broadcast_placeholder')}
            onChange={(e) => setForm({ ...form, text: e.target.value })} />
        </label>
        <label className="field">{t('notif.link')}
          <input inputMode="url" maxLength={500} value={form.link} placeholder="https://…" onChange={(e) => setForm({ ...form, link: e.target.value })} />
          <span className="hint">{t('notif.link_hint')}</span>
        </label>
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <button className="primary big" disabled={busy || !ready}>{t('notif.send_all')}</button>
      </form>

      {ready && (
        <div className="stack-tight">
          <h2>{t('notif.preview')}</h2>
          <NoticeCard text={form.text.trim()} photo={form.photo} link={previewLink} isNew />
        </div>
      )}

      {sent?.length > 0 && <h2>{t('notif.history')}</h2>}
      {sent?.map((n) => (
        <NoticeCard key={n.id} text={n.text} link={n.link} createdAt={n.created_at}
          photo={n.has_photo ? `${BASE}/api/platform/notices/${n.id}/photo` : null}
          footer={<p className="post-stats"><Icon name="eye" size={16} />{t('notif.read_of', { read: n.read, sent: n.sent })}</p>} />
      ))}
    </section>
  )
}
