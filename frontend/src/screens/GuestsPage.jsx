// Раздел «Долги гостей» (право «guest_debts»): «Гости должны нам», список, «+ Гость», карточка.
import { useCallback, useEffect, useState } from 'react'
import GuestCardSheet, { GuestDebt } from '../components/GuestCardSheet'
import Icon from '../components/Icon'
import Money from '../components/Money'
import Sheet from '../components/Sheet'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

function GuestSheet({ guest, onClose, onSaved }) {
  const { t } = useI18n()
  const errorText = useErrorText()
  const [form, setForm] = useState({ name: guest?.name ?? '', phone: guest?.phone ?? '' })
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)

  const save = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      await (guest ? api.patch(`/guests/${guest.id}`, form) : api.post('/guests', form))
      onSaved()
    } catch (err) {
      setError(err)
      setBusy(false)
    }
  }

  return (
    <Sheet title={t(guest ? 'guests.edit' : 'guests.new')} onClose={onClose}>
      <form className="stack" onSubmit={save}>
        <label className="field">{t('suppliers.name')}
          <input value={form.name} required maxLength={80} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        </label>
        <label className="field">{t('suppliers.phone')}
          <input type="tel" value={form.phone} maxLength={30} placeholder="+992 90 000 00 00" onChange={(e) => setForm({ ...form, phone: e.target.value })} />
        </label>
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        <div className="grid-2">
          <button type="button" onClick={onClose}>{t('common.cancel')}</button>
          <button className="primary" disabled={busy}>{t('common.save')}</button>
        </div>
      </form>
    </Sheet>
  )
}

export default function GuestsPage() {
  const { t } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const [showHidden, setShowHidden] = useState(false)
  const [editing, setEditing] = useState(null)
  const [cardId, setCardId] = useState(null)

  const load = useCallback(() => {
    api.get(`/guests${showHidden ? '?include_hidden=true' : ''}`).then(setData).catch(setError)
  }, [showHidden])

  useEffect(() => {
    load()
  }, [load])

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!data) return <p className="muted">{t('common.loading')}</p>

  return (
    <section className="stack">
      <div className="card row-between total-card">
        <div>
          <div className="muted small">{t('guests.total')}</div>
          <Money dirams={data.total_debt} tone={data.total_debt > 0 ? 'income' : undefined} className="big-num" />
        </div>
        <button type="button" className="primary" onClick={() => setEditing('new')}>{t('guests.add')}</button>
      </div>
      <label className="check">
        <input type="checkbox" checked={showHidden} onChange={(e) => setShowHidden(e.target.checked)} />
        {t('suppliers.show_hidden')}
      </label>
      {data.guests.length === 0 && <p className="card muted center-text">{t('guests.empty')}</p>}
      {data.guests.length > 0 && (
        <div className="card list">
          {data.guests.map((g) => (
            <div key={g.id} className={`list-row static ${g.is_active ? '' : 'dimmed'}`}>
              <div className="avatar soft">{g.name.charAt(0).toUpperCase()}</div>
              <button type="button" className="row-link grow" onClick={() => setCardId(g.id)}>
                <strong>{g.name}</strong>
                <div className="muted small">
                  {[g.phone, g.debt_since && t('guests.since', { date: g.debt_since.split('-').reverse().join('.') })].filter(Boolean).join(' · ')}
                </div>
                <GuestDebt debt={g.debt} className="small strong" />
              </button>
              {g.phone && (
                <a className="call-button" href={`tel:${g.phone.replace(/[^\d+]/g, '')}`} aria-label={`${t('suppliers.call')}: ${g.name}`}>
                  <Icon name="phone" size={20} />
                </a>
              )}
            </div>
          ))}
        </div>
      )}
      {editing && (
        <GuestSheet guest={editing === 'new' ? null : editing} onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); toast(t('common.saved')); load() }} />
      )}
      {cardId && !editing && (
        <GuestCardSheet guestId={cardId} onClose={() => setCardId(null)} onEdit={(g) => setEditing(g)}
          onChanged={(text) => { toast(t(text)); load() }} />
      )}
    </section>
  )
}
