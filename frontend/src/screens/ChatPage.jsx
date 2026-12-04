// «Чат с поддержкой»: чайхана пишет администратору программы — ошибка, вопрос, фото экрана.
import ChatView from '../components/ChatView'
import { useI18n } from '../hooks/useI18n'

export default function ChatPage() {
  const { t } = useI18n()
  return <ChatView url="/chat" photoUrl={(id) => `/chat/${id}/photo`} mineIsAdmin={false} peerName={t('chat.support')} peerNote={t('chat.support_note')} />
}
