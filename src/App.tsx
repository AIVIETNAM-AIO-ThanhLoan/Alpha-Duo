import { useCallback, useEffect, useRef, useState } from 'react';
import ChatInput from './components/ChatInput';
import ChatWindow from './components/ChatWindow';
import Header from './components/Header';
import PersonaPicker from './components/PersonaPicker';
import PhoneFrame from './components/PhoneFrame';
import ReminderCard from './components/ReminderCard';
import ReminderSheet from './components/ReminderSheet';
import SuggestionChips from './components/SuggestionChips';
import SummaryCard from './components/SummaryCard';
import { APP_CONFIG } from './config';
import { DEFAULT_ACCOUNT_ID, getAccount } from './data/personas';
import { useTheme } from './hooks/useTheme';
import { ApiError } from './services/apiClient';
import { sendMessage } from './services/chatService';
import { createReminder, deleteReminder, fetchReminders, updateReminder, type NewReminder } from './services/reminderService';
import { fetchSummary } from './services/summaryService';
import type { AccountSummary, AlertAction, AlertData, ChatMessage, DataSource } from './types';
import { uid } from './utils/format';
import type { SeedPayment } from './data/seed';
import { pickReminders, type ReminderView } from './utils/reminders';
import {
  clearHistory,
  loadConversationId,
  loadHistory,
  loadPersonaId,
  saveConversationId,
  savePersonaId,
  saveHistory,
} from './utils/storage';

const GENERIC_ERROR = 'Xin lỗi, đã có lỗi khi kết nối. Bạn thử lại sau nhé.';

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
  const [conversationId, setConversationId] = useState<string | null>(() => loadConversationId(personaId));
  const [summary, setSummary] = useState<AccountSummary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [dataSource, setDataSource] = useState<DataSource | null>(null);
  const [isTyping, setIsTyping] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [reminders, setReminders] = useState<{ asOf: string; items: ReminderView[]; source: DataSource } | null>(null);
  /** Bảng thêm/sửa lời nhắc: null là đóng, 'new' là thêm mới, còn lại là khoản đang sửa */
  const [sheet, setSheet] = useState<'new' | ReminderView | null>(null);
  /** "Đã trả" chỉ ẩn trên máy trong phiên này: backend chưa có chức năng ghi trạng thái nhắc. */
  const [paidReminders, setPaidReminders] = useState<ReadonlySet<string>>(new Set());
  const { theme, toggle: toggleTheme } = useTheme();
  /** Mỗi lần reset/đổi tài khoản tăng lên để bỏ qua câu trả lời đến muộn. */
  const sessionRef = useRef(0);

  const persona = getAccount(personaId);

  useEffect(() => saveHistory(personaId, messages), [personaId, messages]);
  useEffect(() => savePersonaId(personaId), [personaId]);
  useEffect(() => saveConversationId(personaId, conversationId), [personaId, conversationId]);

  // Thẻ tóm tắt: tải lại khi đổi tài khoản hoặc bắt đầu cuộc trò chuyện mới
  const [summaryVersion, setSummaryVersion] = useState(0);
  useEffect(() => {
    let cancelled = false;
    setSummary(null);
    setSummaryLoading(true);
    fetchSummary(personaId)
      .then((r) => {
        if (cancelled) return;
        setSummary(r.summary);
        setDataSource(r.source);
      })
      .catch(() => undefined)
      .finally(() => !cancelled && setSummaryLoading(false));
    return () => {
      cancelled = true;
    };
  }, [personaId, summaryVersion]);

  // Thẻ nhắc: tải khi mở app hoặc đổi tài khoản
  useEffect(() => {
    let cancelled = false;
    setReminders(null);
    setPaidReminders(new Set());
    fetchReminders(personaId)
      .then((r) => !cancelled && setReminders({ asOf: r.asOf, items: pickReminders(r.items, r.asOf), source: r.source }))
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [personaId]);

  const send = useCallback(
    async (text: string) => {
      setMessages((m) => [...m, { id: uid(), role: 'user', content: text, createdAt: Date.now() }]);
      setIsTyping(true);
      const session = sessionRef.current;
      const reply = await replyTo(text, personaId, conversationId, (id, source) => {
        if (session !== sessionRef.current) return;
        setConversationId(id);
        setDataSource(source);
      });
      if (session !== sessionRef.current) return;
      setMessages((m) => [...m, { id: uid(), role: 'assistant', ...reply, createdAt: Date.now() }]);
      setIsTyping(false);
    },
    [personaId, conversationId],
  );

  const resetChat = useCallback((id: string) => {
    sessionRef.current += 1;
    clearHistory(id);
    setMessages([]);
    setConversationId(null);
    setIsTyping(false);
    setSummaryVersion((v) => v + 1);
  }, []);

  const handleSelectPersona = (id: string) => {
    setPickerOpen(false);
    if (id === personaId) return;
    sessionRef.current += 1;
    setIsTyping(false);
    if (APP_CONFIG.clearChatOnPersonaSwitch) {
      clearHistory(personaId);
      clearHistory(id);
      saveConversationId(personaId, null);
      setMessages([]);
      setConversationId(null);
    } else {
      setMessages(loadHistory(id));
      setConversationId(loadConversationId(id));
    }
    setPersonaId(id);
  };

  const editing = sheet && sheet !== 'new' ? sheet : null;

  /** Thay khoản `replaceKey` (nếu có) bằng `item`; khoản vừa thêm/sửa hiện cả khi hạn xa hơn 7 ngày. */
  const putReminder = (replaceKey: string | null, item: SeedPayment, localOnly: boolean) =>
    setReminders((r) => {
      if (!r) return r;
      const [view] = pickReminders([item], r.asOf, Infinity);
      const rest = r.items.filter((x) => x.key !== replaceKey);
      return { ...r, items: [...rest, { ...view, localOnly }].sort((a, b) => a.daysLeft - b.daysLeft) };
    });

  const saveReminder = useCallback(
    async (input: NewReminder, requestId: string) => {
      const { name, amount, dueDate } = input;
      const { item, source } = editing
        ? await updateReminder(personaId, editing.recurId, { name, amount, dueDate }, requestId)
        : await createReminder(personaId, input, requestId);
      putReminder(editing?.key ?? null, item, source !== 'api');
      setSheet(null);
    },
    [personaId, editing],
  );

  const removeReminder = useCallback(
    async (requestId: string) => {
      if (!editing) return;
      await deleteReminder(personaId, editing.recurId, requestId);
      setReminders((r) => r && { ...r, items: r.items.filter((x) => x.key !== editing.key) });
      setSheet(null);
    },
    [personaId, editing],
  );

  const handleAlertAction = (messageId: string, action: AlertAction) => {
    setMessages((m) => m.map((msg) => (msg.id === messageId ? { ...msg, resolved: true } : msg)));
    if (action.reply) send(action.reply);
  };

  return (
    <PhoneFrame>
      <Header persona={persona} isTyping={isTyping} dataSource={dataSource} theme={theme} onToggleTheme={toggleTheme} onOpenPersonaPicker={() => setPickerOpen(true)} onNewChat={() => resetChat(personaId)} />
      <SummaryCard key={persona.userId} persona={persona} summary={summary} loading={summaryLoading} showForecast={dataSource !== 'api'} />
      <ChatWindow
        persona={persona}
        messages={messages}
        isTyping={isTyping}
        onAlertAction={handleAlertAction}
        reminderCard={
          // Đang nối API thật mà nhắc vẫn là dữ liệu mẫu thì không hiện, tránh trộn số.
          reminders && (reminders.source === 'api' || dataSource !== 'api') ? (
            <ReminderCard
              persona={persona}
              reminders={reminders.items}
              paid={paidReminders}
              onPaid={(key) => setPaidReminders((s) => new Set(s).add(key))}
              onEdit={setSheet}
            />
          ) : null
        }
      />
      <div className="bg-surface">
        <SuggestionChips suggestions={persona.suggestions} disabled={isTyping} onPick={(s) => send(s)} />
      </div>
      <ChatInput disabled={isTyping} onSend={send} onAddReminder={reminders ? () => setSheet('new') : undefined} />
      {reminders && (
        <ReminderSheet
          open={sheet !== null}
          today={reminders.asOf}
          editing={editing}
          onSave={saveReminder}
          onDelete={removeReminder}
          onClose={() => setSheet(null)}
        />
      )}
      <PersonaPicker open={pickerOpen} currentId={personaId} onSelect={handleSelectPersona} onClose={() => setPickerOpen(false)} />
    </PhoneFrame>
  );
}

type Reply = Pick<ChatMessage, 'content' | 'kind' | 'alert'>;

/** Lấy câu trả lời cho một tin nhắn; không bao giờ ném lỗi, lỗi được đổi thành câu tiếng Việt. */
async function replyTo(
  text: string,
  userId: string,
  conversationId: string | null,
  onMeta: (conversationId: string | null, source: DataSource) => void,
): Promise<Reply> {
  // Demo thẻ cảnh báo, chưa nối backend
  if (text.toLowerCase().includes(APP_CONFIG.alertTriggerKeyword)) {
    await new Promise((r) => setTimeout(r, APP_CONFIG.mockDelayMs));
    return { content: DEMO_ALERT.title, kind: 'alert', alert: DEMO_ALERT };
  }
  try {
    const result = await sendMessage({ userId, message: text, conversationId });
    onMeta(result.conversationId, result.source);
    return { content: result.reply };
  } catch (err) {
    return { content: err instanceof ApiError ? err.message : GENERIC_ERROR };
  }
}
