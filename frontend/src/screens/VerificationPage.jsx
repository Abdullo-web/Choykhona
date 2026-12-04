// «Подтверждение чайханы»: после регистрации — фото (до 6), телефон, WhatsApp → администратор программы проверяет.
// Пока не подтвердили — в программе только этот экран и чат с администратором.
import Link from 'next/link'
import { useEffect, useState } from 'react'
import Icon from '../components/Icon'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { api } from '../services/api'
import { compressPhoto } from '../services/photo'

const MAX = 6
const BASE = process.env.NEXT_PUBLIC_API_URL || ''

export default function VerificationPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const { me, logout, refresh } = useAuth()
  const isOwner = me.user.role === 'owner'
  const [v, setV] = useState(null)
  const [fresh, setFresh] = useState([]) // новые фото, ещё не отправленные
  const [form, setForm] = useState({ phone: '', whatsapp: '', comment: '' })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [stamp, setStamp] = useState(0) // обновить картинки после удаления

  const load = () => api.get('/verification').then((r) => {
    setV(r)
    setForm((f) => ({ phone: f.phone || r.phone, whatsapp: f.whatsapp || r.whatsapp, comment: f.comment || r.comment }))
    if (r.status === 'approved') refresh()
  }).catch(setError)
  useEffect(() => { load(); const id = setInterval(load, 20000); return () => clearInterval(id) }, []) // eslint-disable-line react-hooks/exhaustive-deps

  if (!v) return error ? <p className="alert">{errorText(error)}</p> : <p className="muted">{t('common.loading')}</p>
  const locked = v.status === 'pending'
  const total = v.photos + fresh.length

  const pick = async (e) => {
    const files = [...(e.target.files || [])].slice(0, MAX - total)
    e.target.value = ''
    try {
      const done = []
      for (const f of files) done.push(await compressPhoto(f))
      setFresh([...fresh, ...done])
    } catch { setError({ code: 'photo_invalid' }) }
  }
  const removeSaved = async (i) => {
    try { setV(await api.del(`/verification/photos/${i}`)); setStamp(Date.now()) } catch (err) { setError(err) }
  }
  const send = async (e) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      setV(await api.post('/verification', { photos: fresh, ...form }))
      setFresh([])
    } catch (err) { setError(err) }
    setBusy(false)
  }

  return (
    <section className="stack verify">
      <div className={`card verify-status verify-${v.status}`}>
        <span className="verify-icon" aria-hidden="true">{{ draft: '📝', pending: '⏳', rejected: '⚠️', approved: '✅' }[v.status]}</span>
        <div className="grow">
          <h2>{t(`verify.title_${v.status}`)}</h2>
          <p className="muted small">{t(`verify.text_${v.status}`)}</p>
          {v.status === 'rejected' && v.note && <p className="verify-note">{t('verify.reason')}: {v.note}</p>}
        </div>
      </div>

      {!isOwner ? <p className="card muted">{t('verify.owner_only')}</p> : (
        <form className="card stack" onSubmit={send}>
          <div>
            <strong>{t('verify.photos')}</strong>
            <p className="muted small">{t('verify.photos_hint', { n: MAX })}</p>
          </div>
          <div className="verify-photos">
            {Array.from({ length: v.photos }, (_, i) => (
              <div key={`s${i}-${stamp}`} className="verify-photo">
                <img src={`${BASE}/api/verification/photos/${i}?v=${stamp}`} alt="" />
                {!locked && <button type="button" aria-label={t('common.delete')} onClick={() => removeSaved(i)}><Icon name="close" size={14} /></button>}
              </div>
            ))}
            {fresh.map((src, i) => (
              <div key={`f${i}`} className="verify-photo new">
                <img src={src} alt="" />
                <button type="button" aria-label={t('common.delete')} onClick={() => setFresh(fresh.filter((_, j) => j !== i))}><Icon name="close" size={14} /></button>
              </div>
            ))}
            {!locked && total < MAX && (
              <label className="verify-add">
                <input type="file" accept="image/*" multiple hidden onChange={pick} />
                <Icon name="camera" size={24} />
                <span className="small">{t('verify.add_photo')}</span>
              </label>
            )}
          </div>
          <div className="grid-2">
            <label className="field">{t('verify.phone')}
              <input type="tel" required disabled={locked} maxLength={30} value={form.phone} placeholder="+992 …" onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </label>
            <label className="field">WhatsApp
              <input type="tel" disabled={locked} maxLength={30} value={form.whatsapp} placeholder="+992 …" onChange={(e) => setForm({ ...form, whatsapp: e.target.value })} />
            </label>
          </div>
          <label className="field">{t('verify.comment')}
            <input disabled={locked} maxLength={300} value={form.comment} placeholder={t('verify.comment_example')} onChange={(e) => setForm({ ...form, comment: e.target.value })} />
          </label>
          {error && <p className="alert" role="alert">{errorText(error)}</p>}
          {!locked && <button className="primary big" disabled={busy || total === 0}>{t(v.status === 'rejected' ? 'verify.resend' : 'verify.send')}</button>}
        </form>
      )}

      <Link href="/chat" className="card notice-chat">
        <span className="notice-icon"><Icon name="chat" size={18} /></span>
        <span className="grow"><strong>{t('verify.chat')}</strong><span className="muted small block">{t('verify.chat_hint')}</span></span>
        <Icon name="chevron" size={18} />
      </Link>
      <button type="button" className="danger" onClick={logout}>{t('more.logout')}</button>
    </section>
  )
}
