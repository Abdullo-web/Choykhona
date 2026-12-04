// Раздел «Карты гостей» (право «loyalty»): виды карт в 3D (за какие блюда штамп, подарок, цвет),
// QR для стойки, список гостей с картами, «Выдать карту».
import { useCallback, useEffect, useState } from 'react'
import Icon from '../components/Icon'
import LoyaltyCard3D from '../components/LoyaltyCard3D'
import { CardSheet, NewCardSheet, num, PosterSheet, ProgramSheet } from '../components/LoyaltySheets'
import { useAuth } from '../hooks/useAuth'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useToast } from '../hooks/useToast'
import { api } from '../services/api'

export default function LoyaltyPage() {
  const { t, localName } = useI18n()
  const errorText = useErrorText()
  const toast = useToast()
  const { me } = useAuth()
  const tenantName = me.tenant.name
  const [programs, setPrograms] = useState(null)
  const [cards, setCards] = useState([])
  const [filter, setFilter] = useState('all')
  const [q, setQ] = useState('')
  const [showHidden, setShowHidden] = useState(false)
  const [editing, setEditing] = useState(null) // 'new' | вид карты
  const [poster, setPoster] = useState(null)
  const [newCard, setNewCard] = useState(false)
  const [openCard, setOpenCard] = useState(null)
  const [error, setError] = useState(null)

  const loadPrograms = useCallback(() => api.get('/loyalty/programs').then(setPrograms).catch(setError), [])
  const loadCards = useCallback(() => {
    const params = new URLSearchParams({ q, include_hidden: showHidden })
    if (filter !== 'all') params.set('program_id', filter)
    api.get(`/loyalty/cards?${params}`).then(setCards).catch(setError)
  }, [q, filter, showHidden])

  useEffect(() => {
    loadPrograms()
  }, [loadPrograms])
  useEffect(() => {
    const timer = setTimeout(loadCards, 250)
    return () => clearTimeout(timer)
  }, [loadCards])

  if (error) return <p className="alert">{errorText(error)}</p>
  if (!programs) return <p className="muted">{t('common.loading')}</p>

  const byId = Object.fromEntries(programs.map((p) => [p.id, p]))
  const reload = () => { loadPrograms(); loadCards() }

  return (
    <section className="stack">
      <p className="muted small">{t('loyalty.intro')}</p>

      <div className="program-rail">
        {programs.map((p) => (
          <div key={p.id} className={`program-item ${p.is_active ? '' : 'dimmed'}`}>
            <LoyaltyCard3D size="mini" tenantName={tenantName} programName={localName(p)} needed={p.stamps_needed}
              stamps={Math.min(2, p.stamps_needed - 1)} guestName={`${t('loyalty.cards_n', { n: p.cards })}`} theme={p.theme}
              flippable={false} />
            <div className="program-meta">
              <span className="small muted ellipsis">{p.dishes.map(localName).join(', ')}</span>
              <span className="small">🎁 {localName({ name_ru: p.reward_ru, name_tj: p.reward_tj })} · {t('loyalty.given_n', { n: p.rewards_given })}</span>
            </div>
            <div className="grid-2">
              <button type="button" onClick={() => setEditing(p)}><Icon name="categories" size={18} /> {t('loyalty.setup')}</button>
              <button type="button" disabled={!p.is_active} onClick={() => setPoster(p)}><Icon name="qr" size={18} /> {t('loyalty.poster_short')}</button>
            </div>
          </div>
        ))}
        <button type="button" className="program-add" onClick={() => setEditing('new')}>
          <Icon name="plus" size={28} />
          <strong>{t('loyalty.new_program')}</strong>
          <span className="small muted">{t('loyalty.new_program_hint')}</span>
        </button>
      </div>

      {programs.length > 0 && (
        <>
          <div className="row-between">
            <h3 className="day-title">{t('loyalty.guests')}</h3>
            <button type="button" className="primary" onClick={() => setNewCard(true)}>{t('loyalty.give_card')}</button>
          </div>
          <div className="search">
            <Icon name="search" size={18} />
            <input type="search" value={q} placeholder={t('loyalty.search')} onChange={(e) => setQ(e.target.value)} />
          </div>
          {programs.length > 1 && (
            <div className="chips scroll-chips">
              {[{ id: 'all' }, ...programs].map((p) => (
                <button key={p.id} type="button" className={`chip ${String(filter) === String(p.id) ? 'active' : ''}`}
                  onClick={() => setFilter(p.id)}>{p.id === 'all' ? t('money.all') : localName(p)}</button>
              ))}
            </div>
          )}
          <label className="check">
            <input type="checkbox" checked={showHidden} onChange={(e) => setShowHidden(e.target.checked)} />
            {t('suppliers.show_hidden')}
          </label>
          {cards.length === 0 && <p className="card muted center-text">{t(q ? 'loyalty.not_found' : 'loyalty.no_cards')}</p>}
          {cards.length > 0 && (
            <div className="card list">
              {cards.map((c) => {
                const progress = Math.min(1, c.stamps / c.stamps_needed)
                return (
                  <button key={c.id} type="button" className={`list-row ${c.is_active ? '' : 'dimmed'}`} onClick={() => setOpenCard(c.id)}>
                    <div className={`avatar lc-avatar lc-theme-${c.theme}`}>{c.name.charAt(0).toUpperCase()}</div>
                    <div className="grow">
                      <strong className="ellipsis block">{c.name}</strong>
                      <div className="muted small ellipsis">
                        {[byId[c.program_id] && localName(byId[c.program_id]), c.phone, `№ ${c.code}`].filter(Boolean).join(' · ')}
                      </div>
                      <div className="stamp-bar" aria-hidden="true"><span style={{ width: `${progress * 100}%` }} /></div>
                    </div>
                    {c.rewards_ready > 0
                      ? <span className="badge gift-badge">🎁 {t('loyalty.ready')}</span>
                      : <span className="num small">{num(c.stamps)}/{c.stamps_needed}</span>}
                  </button>
                )
              })}
            </div>
          )}
        </>
      )}

      {editing && (
        <ProgramSheet program={editing === 'new' ? null : editing} tenantName={tenantName} onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); toast(t('common.saved')); reload() }} />
      )}
      {poster && <PosterSheet program={poster} tenantName={tenantName} onClose={() => setPoster(null)} />}
      {newCard && <NewCardSheet programs={programs} onClose={() => setNewCard(false)} onCreated={reload} />}
      {openCard && <CardSheet cardId={openCard} tenantName={tenantName} onClose={() => setOpenCard(null)} onChanged={reload} />}
    </section>
  )
}
