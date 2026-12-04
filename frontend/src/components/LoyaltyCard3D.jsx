// Карта гостя в 3D: наклоняется за пальцем или мышью, блик бежит по поверхности, пиалы-штампы «выпуклые».
// Нажатие переворачивает карту: на обороте QR и 6 цифр — показать кассиру.
// Одна и та же карта — у гостя в телефоне, в разделе «Карты гостей» и при создании (живой предпросмотр).
import QRCode from 'qrcode'
import { useEffect, useRef, useState } from 'react'
import { useI18n } from '../hooks/useI18n'

export const THEMES = ['cobalt', 'saffron', 'pomegranate', 'emerald', 'night']

// Пиала (штамп) и подарок — тонкие линии, как остальные значки
const PIALA = 'M3 10h18c0 5-4 8.5-9 8.5S3 15 3 10zM8.5 21h7M9 6.5c0-1 1-1.5 1-2.5M13.5 6.5c0-1 1-1.5 1-2.5'
const GIFT = 'M4 11h16v9H4zM3 7h18v4H3zM12 7v13M12 7c-1.5-3-5-3.5-5-1s3 1 5 1zM12 7c1.5-3 5-3.5 5-1s-3 1-5 1z'

function Glyph({ d }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8"
      strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>
  )
}

export function QrSvg({ value, dark = '#0a2a1b', light = '#ffffff', className }) {
  const [svg, setSvg] = useState('')
  useEffect(() => {
    let alive = true
    QRCode.toString(value, { type: 'svg', margin: 1, errorCorrectionLevel: 'M', color: { dark, light } })
      .then((s) => alive && setSvg(s))
      .catch(() => {})
    return () => { alive = false }
  }, [value, dark, light])
  return <div className={`qr ${className ?? ''}`} role="img" aria-label="QR" dangerouslySetInnerHTML={{ __html: svg }} />
}

// Сколько колонок у сетки штампов, чтобы всё помещалось на карте
const columnsFor = (cells) => (cells <= 7 ? cells : cells <= 14 ? Math.ceil(cells / 2) : Math.ceil(cells / 3))

export default function LoyaltyCard3D({
  tenantName, programName, reward, needed, stamps = 0, guestName, code, qrValue,
  theme = 'cobalt', size = 'full', flippable = true, popIndex = null,
}) {
  const { t } = useI18n()
  const scene = useRef(null)
  const [tilt, setTilt] = useState(null) // { rx, ry, mx, my }
  const [flipped, setFlipped] = useState(false)

  const full = Math.floor(stamps)
  const half = stamps - full >= 0.5
  const ready = full >= needed
  const shown = Math.min(full, needed)
  const left = Math.max(0, needed - stamps)
  const cells = needed + 1 // последняя ячейка — подарок

  const onMove = (e) => {
    const box = scene.current.getBoundingClientRect()
    const x = (e.clientX - box.left) / box.width
    const y = (e.clientY - box.top) / box.height
    setTilt({ rx: (0.5 - y) * 16, ry: (x - 0.5) * 22, mx: x * 100, my: y * 100 })
  }

  const style = {
    '--rx': `${tilt?.rx ?? 0}deg`, '--ry': `${tilt?.ry ?? 0}deg`,
    '--mx': `${tilt?.mx ?? 30}%`, '--my': `${tilt?.my ?? 20}%`, '--cols': columnsFor(cells),
  }

  return (
    <div ref={scene} className={`lc-scene lc-${size}`} onPointerMove={onMove} onPointerLeave={() => setTilt(null)}>
      <div
        className={`lc-card lc-theme-${theme} ${tilt ? 'tilting' : ''} ${flipped ? 'flipped' : ''} ${ready ? 'ready' : ''}`}
        style={style}
        role={flippable && qrValue ? 'button' : undefined}
        tabIndex={flippable && qrValue ? 0 : undefined}
        aria-label={flippable && qrValue ? t('loyalty.flip') : undefined}
        onClick={() => flippable && qrValue && setFlipped((f) => !f)}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && flippable && qrValue && setFlipped((f) => !f)}
      >
        <div className="lc-face lc-front">
          <div className="lc-bg"><div className="lc-pattern" /><div className="lc-rosette" /></div>
          <div className="lc-head">
            <span className="lc-tenant">{tenantName}</span>
            <span className="lc-chip" />
          </div>
          <div className="lc-title">{programName || t('loyalty.program_placeholder')}</div>
          <div className="lc-stamps" aria-label={t('loyalty.stamps_of', { n: String(stamps).replace('.', ','), total: needed })}>
            {Array.from({ length: cells }, (_, i) => {
              const gift = i === needed
              const filled = gift ? ready : i < shown
              const isHalf = !gift && !filled && half && i === full
              return (
                <span key={i} className={`lc-stamp ${filled ? 'on' : ''} ${isHalf ? 'half' : ''} ${gift ? 'gift' : ''} ${popIndex === i ? 'pop' : ''}`}>
                  <Glyph d={gift ? GIFT : PIALA} />
                </span>
              )
            })}
          </div>
          <div className="lc-foot">
            <span className="lc-guest">{guestName || ' '}</span>
            <span className="lc-left">
              {ready ? t('loyalty.reward_ready_short') : t('loyalty.left', { n: String(left).replace('.', ',') })}
            </span>
          </div>
          {reward && <div className="lc-reward">🎁 {reward}</div>}
          <div className="lc-shine" />
        </div>
        {flippable && qrValue && (
          <div className="lc-face lc-back">
            <div className="lc-bg"><div className="lc-pattern" /></div>
            <QrSvg value={qrValue} className="lc-qr" />
            <div className="lc-back-text">
              <span className="lc-code num">{code?.replace(/(\d{3})(\d{3})/, '$1 $2')}</span>
              <span>{t('loyalty.show_cashier')}</span>
            </div>
            <div className="lc-shine" />
          </div>
        )}
      </div>
    </div>
  )
}
