// Печать чека на любом принтере через печать браузера (чековый принтер 58 или 80 мм — тоже).
// Ширина бумаги и «печатать сразу после продажи» — настройки этого устройства (у кассы свой принтер).
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { useAuth } from './useAuth'
import { useI18n } from './useI18n'
import { formatDateTime, formatDirams } from '../services/format'

const PrintContext = createContext(null)
const read = (key, fallback) => (typeof window === 'undefined' ? fallback : localStorage.getItem(key) ?? fallback)

export function PrintProvider({ children }) {
  const { t, lang } = useI18n()
  const { me } = useAuth()
  const [paper, setPaperState] = useState(() => read('receiptPaper', '80'))
  const [autoPrint, setAutoState] = useState(() => read('receiptAuto', '0') === '1')
  const [sale, setSale] = useState(null)

  const setPaper = (v) => { localStorage.setItem('receiptPaper', v); setPaperState(v) }
  const setAutoPrint = (v) => { localStorage.setItem('receiptAuto', v ? '1' : '0'); setAutoState(v) }
  const printSale = useCallback((s) => setSale(s), [])

  // Чек нарисован — печатаем, потом убираем
  useEffect(() => {
    if (!sale) return undefined
    document.body.classList.add('printing-receipt')
    const done = () => { document.body.classList.remove('printing-receipt'); setSale(null) }
    window.addEventListener('afterprint', done, { once: true })
    const timer = setTimeout(() => window.print(), 50)
    return () => { clearTimeout(timer); window.removeEventListener('afterprint', done) }
  }, [sale])

  const name = (l) => `${lang === 'tj' ? l.name_tj : l.name_ru}${l.half ? ' ½' : ''}`
  const how = sale && (sale.kind === 'staff' ? t('sale.staff_lunch') : sale.kind === 'credit' ? `${t('sale.credit')} · ${sale.guest_name}` : t(`methods.${sale.method}`))

  return (
    <PrintContext.Provider value={{ paper, setPaper, autoPrint, setAutoPrint, printSale }}>
      {children}
      {sale && (
        <div id="print-receipt" className={`paper-${paper}`} aria-hidden="true">
          <div className="pr-center pr-big">{me?.tenant.name}</div>
          <div className="pr-center">{formatDateTime(sale.created_at)}</div>
          <div className="pr-center">{t('print.check', { n: sale.id })}{sale.comment && ` · ${sale.comment}`}</div>
          <div className="pr-line" />
          {sale.lines.map((l, i) => (
            <div key={i} className="pr-item">
              <div>{name(l)}</div>
              <div className="pr-row"><span>{l.qty} × {formatDirams(l.unit_price)}</span><span>{formatDirams(l.line_total)}</span></div>
            </div>
          ))}
          <div className="pr-line" />
          <div className="pr-row pr-big"><span>{t('sale.total')}</span><span>{formatDirams(sale.kind === 'staff' ? 0 : sale.total)} {t('common.som')}</span></div>
          <div className="pr-row"><span>{t('print.paid')}</span><span>{how}</span></div>
          <div className="pr-row"><span>{t('print.cashier')}</span><span>{sale.author_name}</span></div>
          <div className="pr-line" />
          <div className="pr-center">{t('print.thanks')}</div>
        </div>
      )}
    </PrintContext.Provider>
  )
}

export const usePrint = () => useContext(PrintContext)
