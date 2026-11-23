import { useCallback, useEffect, useRef, useState } from 'react';
import ChatInput from './components/ChatInput';
import ChatWindow from './components/ChatWindow';
import Header from './components/Header';
import PersonaPicker from './components/PersonaPicker';
import PhoneFrame from './components/PhoneFrame';
import SuggestionChips from './components/SuggestionChips';
import SummaryCard from './components/SummaryCard';
import { APP_CONFIG } from './config';
import { DEFAULT_ACCOUNT_ID, getAccount } from './data/personas';
import { useTheme } from './hooks/useTheme';
import { sendMessage } from './services/chatService';
import type { AlertAction, AlertData, ChatMessage } from './types';
import { uid } from './utils/format';
import { clearHistory, loadHistory, loadPersonaId, savePersonaId, saveHistory } from './utils/storage';

/** Thẻ cảnh báo demo (sau này sẽ do AI/hệ thống sinh ra). */
const DEMO_ALERT: AlertData = {
  title: 'Chi tiêu vượt mức dự kiến',
  description:
    'Tuần này bạn đã chi 1.450.000đ cho ăn uống, cao hơn 38% so với trung bình. Nếu giữ tốc độ này, số dư có thể không đủ tới ngày nhận lương.',
  level: 'warning',
  actions: [
    { label: 'Xem chi tiết', variant: 'primary', reply: 'Cho tôi xem chi tiết chi tiêu tuần này' },
    { label: 'Để sau', variant: 'secondary' },
  ],
};

export default function App() {
  const [personaId, setPersonaId] = useState(() => {
    const saved = loadPersonaId();
    return saved ? getAccount(saved).userId : DEFAULT_ACCOUNT_ID;
  });
  const [messages, setMessages] = useState<ChatMessage[]>(() => loadHistory(personaId));
  const [isTyping, setIsTyping] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const { theme, toggle: toggleTheme } = useTheme();
  /** Mỗi lần reset/đổi tài khoản tăng lên để bỏ qua câu trả lời đến muộn. */
  const sessionRef = useRef(0);

  const persona = getAccount(personaId);

  useEffect(() => saveHistory(personaId, messages), [personaId, messages]);
  useEffect(() => savePersonaId(personaId), [personaId]);

  const send = useCallback(
    async (text: string, image?: string) => {
      const userMsg: ChatMessage = { id: uid(), role: 'user', content: text, image, createdAt: Date.now() };
      const history = [...messages, userMsg];
      setMessages(history);
      setIsTyping(true);
      const session = sessionRef.current;

      // Demo thẻ cảnh báo
      if (text.toLowerCase().includes(APP_CONFIG.alertTriggerKeyword)) {
        await new Promise((r) => setTimeout(r, APP_CONFIG.mockDelayMs));
        if (session !== sessionRef.current) return;
        setMessages((m) => [...m, { id: uid(), role: 'assistant', content: DEMO_ALERT.title, kind: 'alert', alert: DEMO_ALERT, createdAt: Date.now() }]);
        setIsTyping(false);
        return;
      }

      let reply: string;
      try {
        reply = await sendMessage(history, personaId, image);
      } catch {
        reply = 'Xin lỗi, đã có lỗi khi kết nối. Bạn thử lại sau nhé.';
      }
      if (session !== sessionRef.current) return;
      setMessages((m) => [...m, { id: uid(), role: 'assistant', content: reply, createdAt: Date.now() }]);
      setIsTyping(false);
    },
    [messages, personaId],
  );

  const resetChat = useCallback((id: string) => {
    sessionRef.current += 1;
    clearHistory(id);
    setMessages([]);
    setIsTyping(false);
  }, []);

  const handleSelectPersona = (id: string) => {
    setPickerOpen(false);
    if (id === personaId) return;
    sessionRef.current += 1;
    setIsTyping(false);
    if (APP_CONFIG.clearChatOnPersonaSwitch) {
      clearHistory(personaId);
      clearHistory(id);
      setMessages([]);
    } else {
      setMessages(loadHistory(id));
    }
    setPersonaId(id);
  };

  const handleAlertAction = (messageId: string, action: AlertAction) => {
    setMessages((m) => m.map((msg) => (msg.id === messageId ? { ...msg, resolved: true } : msg)));
    if (action.reply) send(action.reply);
  };

  return (
    <PhoneFrame>
      <Header persona={persona} isTyping={isTyping} theme={theme} onToggleTheme={toggleTheme} onOpenPersonaPicker={() => setPickerOpen(true)} onNewChat={() => resetChat(personaId)} />
      <SummaryCard key={persona.userId} persona={persona} />
      <ChatWindow persona={persona} messages={messages} isTyping={isTyping} onAlertAction={handleAlertAction} />
      <div className="bg-surface">
        <SuggestionChips suggestions={persona.suggestions} disabled={isTyping} onPick={(s) => send(s)} />
      </div>
      <ChatInput disabled={isTyping} onSend={send} />
      <PersonaPicker open={pickerOpen} currentId={personaId} onSelect={handleSelectPersona} onClose={() => setPickerOpen(false)} />
    </PhoneFrame>
  );
}
