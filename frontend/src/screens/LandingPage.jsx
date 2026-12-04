// Сайт программы — первая страница перед входом (для новых чайхан, которые хотят подписку).
// Стиль: огромный заголовок с маркером и плашкой, чек-лист, окно программы с подсказкой и стрелкой,
// плитки возможностей. Кнопка «Войти» открывает обычный вход.
import LangSwitch from '../components/LangSwitch'
import Logo from '../components/Logo'
import { useI18n } from '../hooks/useI18n'

const Check = () => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10" /></svg>
)

// Примеры закупок в окне программы (не настоящие данные)
const ROWS = [
  { who: 'Мясник Далер', what: { ru: 'Говядина, 30 кг', tj: 'Гӯшти гов, 30 кг' }, sum: '3 150,00', date: '12.03.2026', doc: 'чек_0312.jpg' },
  { who: 'Бозори Шоҳмансур', what: { ru: 'Лук, морковь, зелень', tj: 'Пиёз, сабзӣ, кабудӣ' }, sum: '486,50', date: '12.03.2026', doc: 'накладная_118.pdf' },
  { who: 'Рис «Девзира»', what: { ru: '2 мешка по 25 кг', tj: '2 халта, 25 кг' }, sum: '1 400,00', date: '11.03.2026', doc: null },
  { who: 'Масло хлопковое', what: { ru: '20 л', tj: '20 л' }, sum: '560,00', date: '10.03.2026', doc: 'чек_0310.jpg' },
]

export default function LandingPage({ info, onLogin, onSignup }) {
  const { t, lang } = useI18n()
  const canSignup = info?.signup_open !== false
  const contacts = [
    info?.whatsapp && { href: `https://wa.me/${info.whatsapp.replace(/[^\d]/g, '')}`, label: 'WhatsApp' },
    info?.telegram && { href: `https://t.me/${info.telegram.replace(/^@/, '')}`, label: 'Telegram' },
    info?.phone && { href: `tel:${info.phone.replace(/[^\d+]/g, '')}`, label: info.phone },
  ].filter(Boolean)
  const [before, highlight, middle, chip] = [t('landing.h1_a'), t('landing.h1_mark'), t('landing.h1_b'), t('landing.h1_chip')]

  return (
    <div className="landing">
      <div className="landing-bar">{t('landing.news')}</div>
      <header className="landing-head">
        <div className="landing-wrap landing-head-row">
          <span className="landing-brand"><Logo size={32} /> {t('app.title')}</span>
          <LangSwitch />
          <button type="button" className="landing-login" onClick={onLogin}>{t('landing.login')}</button>
          {canSignup && <button type="button" className="ink landing-head-signup" onClick={onSignup}>{t('landing.signup_short')}</button>}
        </div>
      </header>

      <section className="landing-wrap landing-hero">
        <div className="landing-eyebrow">{t('landing.eyebrow')} <span>RU · TJ</span></div>
        <h1 className="landing-h1">
          {before} <span className="mark landing-mark">{highlight}</span> {middle} <span className="landing-chip">{chip}</span>
        </h1>
        <div className="landing-points">
          <p>{t('landing.sub')}</p>
          {['p1', 'p2', 'p3'].map((k) => <div key={k} className="landing-point"><Check />{t(`landing.${k}`)}</div>)}
        </div>
        <div className="landing-ctas">
          <div className="landing-cta-main">
            {canSignup
              ? <button type="button" className="primary big" onClick={onSignup}>{t('landing.start')} ›</button>
              : <button type="button" className="primary big" onClick={onLogin}>{t('landing.login_cta')} ›</button>}
            <span className="landing-note">{t('landing.no_card')}</span>
          </div>
          <button type="button" className="landing-link-btn" onClick={onLogin}>{t('landing.login_cta')}</button>
        </div>
        <div className="landing-chips">
          {t('landing.all_in_one')}
          <span>{t('landing.c1')}</span><span>{t('landing.c2')}</span><span>{t('landing.c3')}</span>
        </div>
      </section>

      <section className="landing-wrap">
        <div className="landing-stage dots">
          <div className="landing-window" aria-label={t('landing.window')}>
            <div className="landing-window-top"><i /><i /><i /> <span>{t('app.title')} · {t('landing.purchases')}</span></div>
            <div className="landing-window-body">
              <div className="landing-side">
                {['nav.home', 'nav.sale', 'nav.money', 'landing.side_stock', 'more.suppliers', 'nav.reports'].map((k, i) => (
                  <span key={k} className={i === 3 ? 'on' : ''}>{t(k)}</span>
                ))}
              </div>
              <div className="landing-table">
                <div className="landing-row landing-row-head">
                  <span>{t('landing.col_who')}</span><span>{t('landing.col_sum')}</span><span>{t('landing.col_date')}</span><span className="landing-doc">{t('landing.col_doc')}</span>
                </div>
                {ROWS.map((r) => (
                  <div key={r.who} className="landing-row">
                    <span><strong>{r.who}</strong><small>{r.what[lang] ?? r.what.ru}</small></span>
                    <span className="num">{r.sum}</span>
                    <span>{r.date}</span>
                    <span className={`landing-doc ${r.doc ? 'has' : ''}`}>{r.doc ?? t('landing.on_credit')}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="landing-tip">
            <svg width="70" height="64" viewBox="0 0 70 64" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M64 8C40 4 18 14 14 42" /><path d="M6 34l8 10 9-9" /></svg>
            <span>{t('landing.tip')}</span>
          </div>
          <div className="landing-fade" />
        </div>
        <div className="landing-strip">
          <strong>{t('landing.inside')}</strong>
          {['nav.sale', 'nav.money', 'nav.stock', 'more.suppliers', 'more.guests', 'nav.reports', 'more.assistant', 'more.journal', 'more.loyalty'].map((k) => <span key={k}>{t(k)}</span>)}
        </div>
      </section>

      <section id="features" className="landing-wrap landing-features">
        <h2 className="landing-h2">{t('landing.f_title')} <span>{t('landing.f_title_muted')}</span></h2>
        <div className="landing-grid landing-grid-2">
          <article className="landing-tile dots">
            <h3>{t('landing.f1')} <span>{t('landing.f1_muted')}</span></h3>
            <div className="landing-receipt">
              <div><strong>{t('landing.r_plov')}</strong><span>2 × 30,00</span></div>
              <div><strong>{t('landing.r_tea')}</strong><span>1 × 8,00</span></div>
              <hr />
              <div className="landing-receipt-total"><span>{t('sale.total')}</span><span className="num">68,00</span></div>
              <p>{t('landing.r_written')}</p>
            </div>
          </article>
          <article className="landing-tile landing-tile-ink">
            <h3>{t('landing.f2')} <span>{t('landing.f2_muted')}</span></h3>
            <div className="landing-card">
              <div className="landing-card-top"><span>{t('landing.demo_tenant')}</span><i /></div>
              <strong>{t('landing.card_name')}</strong>
              <div className="landing-card-stamps">{[1, 1, 1, 1, 0, 0, 2].map((s, i) => <i key={i} className={s === 1 ? 'on' : s === 2 ? 'gift' : ''} />)}</div>
              <div className="landing-card-foot"><b>{t('landing.demo_guest')}</b><span>{t('loyalty.left', { n: 2 })}</span></div>
            </div>
          </article>
        </div>
        <div className="landing-grid landing-grid-3">
          <article className="landing-tile landing-tile-white">
            <h3>{t('landing.f3')} <span>{t('landing.f3_muted')}</span></h3>
            <div className="landing-debts">
              <div><span>Мясник Далер</span><b className="tone-expense">1 240,00</b></div>
              <div><span>Рис «Девзира»</span><b className="tone-expense">700,00</b></div>
              <div><span>Бозори Шоҳмансур</span><b className="tone-income">{t('landing.paid')}</b></div>
            </div>
          </article>
          <article className="landing-tile landing-tile-white">
            <h3>{t('landing.f4')} <span>{t('landing.f4_muted')}</span></h3>
            <div className="landing-bars" aria-hidden="true">{[45, 62, 52, 78, 70, 100, 88].map((h, i) => <i key={i} style={{ height: `${h}%` }} className={h === 100 ? 'top' : ''} />)}</div>
            <p className="landing-note">{t('landing.bars_note')}</p>
          </article>
          <article className="landing-tile landing-tile-white">
            <h3>{t('landing.f5')} <span>{t('landing.f5_muted')}</span></h3>
            <div className="landing-todo">
              {[['landing.t1', 1], ['landing.t2', 1], ['landing.t3', 0], ['landing.t4', 0]].map(([k, done]) => (
                <div key={k}><i className={done ? 'done' : ''}>{done ? <Check /> : null}</i>{t(k)}</div>
              ))}
            </div>
            <span className="landing-copy">{t('assistant.copy')}</span>
          </article>
        </div>
      </section>

      <section className="landing-wrap landing-langs">
        <h2 className="landing-h2">{t('landing.l_title')} <span>{t('landing.l_muted')}</span></h2>
        <div className="landing-pills">
          <span>Фурӯш · Пул · Анбор</span><span>{t('landing.pill_perms')}</span><span>{t('more.journal')}</span><span>{t('landing.pill_backup')}</span>
        </div>
      </section>

      <section className="landing-wrap">
        <div className="landing-final">
          <h2>{t('landing.final_a')} <span>{t('landing.final_mark')}</span></h2>
          <p>{t('landing.final_text2')}</p>
          {canSignup && <button type="button" className="landing-lime" onClick={onSignup}>{t('landing.start')}</button>}
          {contacts.length > 0 && (
            <div className="landing-contacts">
              <span>{t('landing.questions')}</span>
              {contacts.map((c) => <a key={c.label} href={c.href} target="_blank" rel="noreferrer">{c.label}</a>)}
            </div>
          )}
        </div>
      </section>

      <footer className="landing-wrap landing-foot">
        <span>{t('app.title')} · {t('landing.foot')}</span>
      </footer>
    </div>
  )
}
