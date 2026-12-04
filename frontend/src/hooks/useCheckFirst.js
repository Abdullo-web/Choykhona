// «Странные суммы»: при первом нажатии показываем предупреждения, при втором («Да, всё верно») — сохраняем.
// Если человек поменял цифры — предупреждение покажется заново.
import { useState } from 'react'

export function useCheckFirst() {
  const [shown, setShown] = useState(null) // { key, messages }
  // Вернёт true, если можно сохранять; false — показали предупреждение
  const passes = (messages, key) => {
    if (!messages.length || shown?.key === key) return true
    setShown({ key, messages })
    return false
  }
  const visible = (key) => (shown && shown.key === key ? shown.messages : [])
  return { passes, visible }
}
