import { useCallback, useEffect, useRef, useState } from 'react';
import ChallengePicker from './components/ChallengePicker';
import ChatInput from './components/ChatInput';
import ChatWindow from './components/ChatWindow';
import Header from './components/Header';
import PersonaPicker from './components/PersonaPicker';
import PhoneFrame from './components/PhoneFrame';
import ReminderCard from './components/ReminderCard';
import ReminderSheet from './components/ReminderSheet';
import SuggestionChips from './components/SuggestionChips';
import StreakBar from './components/StreakBar';
import StreakCard from './components/StreakCard';
import StreakChip from './components/StreakChip';
import SummaryCard from './components/SummaryCard';
import { APP_CONFIG } from './config';
import { DEFAULT_ACCOUNT_ID, getAccount } from './data/personas';
import { useChallenge } from './hooks/useChallenge';
import { useReminders } from './hooks/useReminders';
import { useSummary } from './hooks/useSummary';
import { useTheme } from './hooks/useTheme';
import { ApiError } from './services/apiClient';
import { sendMessage } from './services/chatService';
import type { AlertAction, AlertData, ChatMessage, DataSource } from './types';
import { newRequestId } from './services/apiClient';
import { uid } from './utils/format';
import { addressee } from './utils/streak';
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
  const [dataSource, setDataSource] = useState<DataSource | null>(null);
  const [isTyping, setIsTyping] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const { theme, toggle: toggleTheme } = useTheme();
  /** Mỗi lần reset/đổi tài khoản tăng lên để bỏ qua câu trả lời đến muộn. */
  const sessionRef = useRef(0);

  const persona = getAccount(personaId);

  useEffect(() => saveHistory(personaId, messages), [personaId, messages]);
  useEffect(() => savePersonaId(personaId), [personaId]);
  useEffect(() => saveConversationId(personaId, conversationId), [personaId, conversationId]);

  // Thẻ tóm tắt tải lại khi đổi tài khoản hoặc bắt đầu cuộc trò chuyện mới
  const [summaryVersion, setSummaryVersion] = useState(0);
  const { summary, loading: summaryLoading } = useSummary(personaId, summaryVersion, setDataSource);
  const reloadSummary = useCallback(() => setSummaryVersion((v) => v + 1), []);
  const reminders = useReminders(personaId, reloadSummary);
  const streak = useChallenge(personaId);
  const [streakOpen, setStreakOpen] = useState(false);
  const [challengePickerOpen, setChallengePickerOpen] = useState(false);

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

  const setSuggestionState = (messageId: string, state: ChatMessage['suggestionState']) =>
    setMessages((m) => m.map((msg) => (msg.id === messageId ? { ...msg, suggestionState: state } : msg)));

  /** Người dùng bấm "Tạo lời nhắc": lúc này mới ghi, bằng API lời nhắc thường. */
  const handleCreateSuggested = async (message: ChatMessage) => {
    if (!message.suggestion || !message.suggestionRequestId) return;
    await reminders.addSuggested(message.suggestion, message.suggestionRequestId);
    setSuggestionState(message.id, 'saved');
  };

  const setChallengeState = (messageId: string, state: ChatMessage['challengeState']) =>
    setMessages((m) => m.map((msg) => (msg.id === messageId ? { ...msg, challengeState: state } : msg)));

  /** Người dùng bấm "Bắt đầu": lúc này mới tạo thử thách, bằng API thử thách. */
  const handleStartChallenge = async (message: ChatMessage) => {
    const draft = message.challengeDraft;
    if (!draft || !message.challengeRequestId) return;
    const { keyword, targetDays, dailyAmount } = draft;
    await streak.start({ keyword, targetDays, dailyAmount }, message.challengeRequestId);
    setChallengeState(message.id, 'started');
  };

  /** Chip "Giữ chuỗi" và nút "Chọn thử thách tiếp theo": mở bảng chọn, không gửi tin vào chat. */
  const suggestChallenge = () => {
    setStreakOpen(false);
    setChallengePickerOpen(true);
  };

  const handleAlertAction = (messageId: string, action: AlertAction) => {
    setMessages((m) => m.map((msg) => (msg.id === messageId ? { ...msg, resolved: true } : msg)));
    if (action.reply) send(action.reply);
  };

  return (
    <PhoneFrame>
      <Header persona={persona} isTyping={isTyping} dataSource={dataSource} theme={theme} onToggleTheme={toggleTheme} onOpenPersonaPicker={() => setPickerOpen(true)} onNewChat={() => resetChat(personaId)} />
      <SummaryCard key={persona.userId} persona={persona} summary={summary} loading={summaryLoading} fromApi={dataSource === 'api'} />
      {streak.challenge && streak.challenge.phase !== 'ended' && (
        <StreakBar
          challenge={streak.challenge}
          busy={streak.busy}
          onOpen={() => setStreakOpen(true)}
          onRescueYesterday={() => streak.checkin({ result: 'missed', rescue: true, day: 'yesterday' }).catch(() => setStreakOpen(true))}
        />
      )}
      <ChatWindow
        persona={persona}
        messages={messages}
        isTyping={isTyping}
        onAlertAction={handleAlertAction}
        onCreateSuggested={handleCreateSuggested}
        onDismissSuggested={(id) => setSuggestionState(id, 'dismissed')}
        onStartChallenge={handleStartChallenge}
        onDismissChallenge={(id) => setChallengeState(id, 'dismissed')}
        reminderCard={
          // Đang nối API thật mà nhắc vẫn là dữ liệu mẫu thì không hiện, tránh trộn số.
          reminders.data && (reminders.data.source === 'api' || dataSource !== 'api') ? (
            <ReminderCard
              persona={persona}
              reminders={reminders.data.items}
              paid={reminders.paid}
              onPaid={reminders.markPaid}
              onEdit={reminders.openEdit}
            />
          ) : null
        }
      />
      <div className="bg-surface">
        <SuggestionChips
          leading={<StreakChip challenge={streak.challenge} disabled={isTyping} onSuggest={suggestChallenge} onOpen={() => setStreakOpen(true)} />}
          suggestions={persona.suggestions}
          disabled={isTyping}
          onPick={(s) => send(s)}
        />
      </div>
      <ChatInput disabled={isTyping} onSend={send} onAddReminder={reminders.data ? reminders.openNew : undefined} />
      {reminders.data && (
        <ReminderSheet
          open={reminders.sheetOpen}
          today={reminders.data.asOf}
          editing={reminders.editing}
          onSave={reminders.save}
          onDelete={reminders.remove}
          onClose={reminders.closeSheet}
        />
      )}
      {streak.challenge && (
        <StreakCard
          open={streakOpen}
          challenge={streak.challenge}
          you={addressee(persona.profile.writingStyle.addressing)}
          busy={streak.busy}
          error={streak.error}
          cheer={streak.cheer}
          onCheckin={streak.checkin}
          onStop={async () => {
            await streak.stop();
            setStreakOpen(false);
          }}
          onNewChallenge={suggestChallenge}
          onClose={() => {
            setStreakOpen(false);
            streak.clearError();
          }}
        />
      )}
      <ChallengePicker
        open={challengePickerOpen}
        userId={personaId}
        onStart={async (input, requestId) => {
          await streak.start(input, requestId);
          setStreakOpen(true);
        }}
        onClose={() => setChallengePickerOpen(false)}
      />
      <PersonaPicker open={pickerOpen} currentId={personaId} onSelect={handleSelectPersona} onClose={() => setPickerOpen(false)} />
    </PhoneFrame>
  );
}

type Reply = Pick<ChatMessage, 'content' | 'kind' | 'alert' | 'suggestion' | 'suggestionRequestId' | 'challengeDraft' | 'challengeRequestId'>;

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
    return {
      content: result.reply,
      ...(result.suggestion && { suggestion: result.suggestion, suggestionRequestId: newRequestId() }),
      ...(result.challengeDraft && { challengeDraft: result.challengeDraft, challengeRequestId: newRequestId() }),
    };
  } catch (err) {
    return { content: err instanceof ApiError ? err.message : GENERIC_ERROR };
  }
}
