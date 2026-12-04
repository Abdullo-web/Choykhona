// Карточка денежной записи: подробности и кнопка «Удалить» (если можно).
import { useState } from 'react'
import { useErrorText, useI18n } from '../hooks/useI18n'
import { useDanger } from '../hooks/useDanger'
import { api } from '../services/api'
import { formatDateTime } from '../services/format'
import { MethodBadge } from './MethodPicker'
import Money from './Money'
import Sheet from './Sheet'

export default function TransactionSheet({ item, onClose, onDeleted }) {
  const { t, lang } = useI18n()
  const confirmDanger = useDanger()
  const errorText = useErrorText()
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const income = item.type === 'income'
  const category = lang === 'tj' ? item.category_tj : item.category_ru

  const remove = async () => {
    const ok = await confirmDanger({ title: t('money.delete_confirm'), run: (h) => api.del(`/money/${item.id}`, h) })
    if (ok) onDeleted()
  }

  return (
    <Sheet title={t(income ? 'money.income' : 'money.expense')} onClose={onClose}>
      <div className="stack">
        <Money dirams={income ? item.amount : -item.amount} sign tone={income ? 'income' : 'expense'} className="amount-big" />
        <dl className="details">
          <dt>{t('money.category')}</dt><dd>{category}</dd>
          <dt>{t('money.method')}</dt><dd><MethodBadge method={item.method} /> {t(`methods.${item.method}`)}</dd>
          <dt>{t('money.date')}</dt><dd>{item.date.split('-').reverse().join('.')}</dd>
          <dt>{t('money.recorded')}</dt><dd>{formatDateTime(item.created_at)} · {item.author_name}</dd>
          {item.comment && (<><dt>{t('money.comment')}</dt><dd>{item.comment}</dd></>)}
        </dl>
        {item.source !== 'manual' && <p className="note">{t(`money.from_${item.source}`)}</p>}
        {error && <p className="alert" role="alert">{errorText(error)}</p>}
        {item.can_delete && (
          <button type="button" className="danger" onClick={remove} disabled={busy}>{t('money.delete')}</button>
        )}
      </div>
    </Sheet>
  )
}
