/**
 * 3 tài khoản mẫu (dữ liệu giả). Mỗi tài khoản gồm:
 * - Hồ sơ, người nhận, giao dịch theo mô hình DynamoDB (src/types/models.ts)
 * - Phần giao diện: avatar, lời chào, câu gợi ý, câu trả lời mock với giọng riêng
 *
 * Giao dịch được sinh tự động (~30 giao dịch / 6 tuần) bởi `buildAccount` từ các mẫu bên dưới.
 * Câu trả lời mock có chỗ trống ({balance}, {spent}, ...) được điền bằng số chuẩn trong seed
 * (src/data/seed.ts), cùng số với thẻ tóm tắt và backend. Danh sách chỗ trống: `fillReply` trong utils/finance.ts.
 */
import type { DemoAccount } from '../types';
import { buildAccount, type AccountSeed } from './generate';

const SUGGESTIONS = ['Còn đủ tiền tới lương không?', 'Tuần này phải trả gì?', 'Tháng này tôi tiêu bao nhiêu?', 'Bao giờ mình hết tiền?'];

export const ACCOUNT_SEEDS: AccountSeed[] = [
  // ---------------------------------------------------------------- Minh
  {
    ui: {
      userId: 'minh',
      initial: 'M',
      avatarClass: 'bg-sky-500',
      paydayLabel: 'Nhận trợ cấp',
      reminderTitles: { soon: 'Sắp tới hạn nè 📌', overdue: 'Có khoản quá hạn, bạn trả sớm nhé', done: 'Xong hết rồi nha 🙌' },
      moneyUnit: 'đ',
      greeting:
        'Yo Minh! 👋 Mình là trợ lý ví của bạn nè. Hỏi mình còn đủ tiền tới lương ko, tuần này phải trả gì hay tháng này tiêu bao nhiêu nha 😎',
      suggestions: SUGGESTIONS,
      replies: {
        spending: [
          'Tháng này bạn đã chi **{spent}** rồi đó 😅\n\nTop khoản chi:\n{topList}\n\nNhớ chừa lại chút để cuối tháng không phải ăn mì gói nha 😉',
        ],
        enough: ['Ổn áp nha, còn **{balance}**, tới ngày nhận trợ cấp {payday} vẫn dư **{leftover}** 😎'],
        // Thiếu tiền: nói thẳng, bình tĩnh, không đùa, không emoji (luật 4 của prompt).
        short: [
          'Với số dư **{balance}** thì tới {runOut} là cạn, trước ngày nhận trợ cấp {daysBefore} ngày.\n\nMấy ngày tới bạn nên bớt các khoản không cần thiết để cầm cự tới {payday}.',
        ],
        upcoming: ['7 ngày tới bạn có mấy khoản nè 📌\n{upcomingList}\n\nTổng cộng **{upcomingTotal}** nha.'],
        greeting: ['Hello hello 👋 Cần gì cứ hỏi mình nha!'],
        fallback: [
          'Hmm mình chưa hiểu lắm 😅 Bạn thử hỏi kiểu "tháng này tiêu bao nhiêu" hay "tuần này phải trả gì" xem!',
          'Đây là bản demo nên mình trả lời giả lập thôi nè 🤖 Bấm mấy gợi ý bên dưới thử đi!',
        ],
      },
    },
    openingBalance: 1_800_000,
    profile: {
      displayName: 'Minh',
      age: 20,
      occupation: 'Sinh viên',
      payday: 5,
      monthlyIncome: 4_500_000,
      isDemo: true,
      writingStyle: {
        tone: 'casual',
        addressing: 'mình - bạn',
        usesEmoji: true,
        usesAbbreviations: true,
        avgMessageLength: 35,
        typicalPhrases: ['ok nha', 'đc ko', 'hic', 'tháng này cháy túi r'],
      },
      recentMood: 'hào hứng',
    },
    activeHours: [8, 23],
    income: { merchant: 'Bố mẹ chuyển', note: 'Trợ cấp hằng tháng', contactId: 'c_minh_me' },
    contacts: [
      { contactId: 'c_minh_me', name: 'Nguyễn Thị Mai', accountNumber: '1902345678', bankName: 'Ngân hàng Hoa Sen', relation: 'mẹ', isTrusted: true },
      { contactId: 'c_minh_tuan', name: 'Trần Minh Tuấn', accountNumber: '0451239876', bankName: 'Ngân hàng Trúc Xanh', relation: 'bạn cùng phòng', isTrusted: true },
      { contactId: 'c_minh_shop', name: 'Shop Áo Thun Online', accountNumber: '8800112233', bankName: 'Ngân hàng Mai Vàng', relation: 'người bán online', isTrusted: false },
    ],
    fixed: [
      { daysAgo: 6, hour: 20, type: 'transfer', amount: 1_200_000, category: 'bills', contactId: 'c_minh_tuan', note: 'Tiền phòng tháng này' },
      { daysAgo: 36, hour: 21, type: 'transfer', amount: 1_200_000, category: 'bills', contactId: 'c_minh_tuan', note: 'Tiền phòng tháng trước' },
      { daysAgo: 15, hour: 22, type: 'transfer', amount: 189_000, category: 'shopping', contactId: 'c_minh_shop', note: 'Áo thun' },
      { daysAgo: 2, hour: 23, type: 'transfer', amount: 450_000, category: 'shopping', contactId: 'c_minh_shop', note: 'Đặt cọc giày', status: 'pending_review' },
    ],
    templates: [
      { category: 'food', merchants: ['Quán cơm tấm Cô Ba', 'Bánh mì Góc Phố', 'Căng tin trường', 'Bún bò Dì Năm'], min: 25_000, max: 55_000, weight: 6 },
      { category: 'food', merchants: ['Quán Trà Chiều', 'Cafe Sân Thượng'], min: 25_000, max: 55_000, weight: 4, note: 'Trà sữa / cafe' },
      { category: 'transport', merchants: ['Xe ôm công nghệ', 'Cây xăng'], min: 15_000, max: 50_000, weight: 3 },
      { category: 'entertainment', merchants: ['Rạp phim Ánh Sao', 'Nạp game'], min: 50_000, max: 150_000, weight: 2 },
      { category: 'shopping', merchants: ['Nhà sách Trí Tuệ', 'Cửa hàng tiện lợi 24h'], min: 30_000, max: 200_000, weight: 2 },
      { category: 'other', merchants: ['Tiệm photo Thành Đạt'], min: 5_000, max: 30_000, weight: 1, note: 'In tài liệu' },
    ],
    randomCount: 24,
  },

  // ---------------------------------------------------------------- Lan
  {
    ui: {
      userId: 'lan',
      initial: 'L',
      avatarClass: 'bg-emerald-500',
      paydayLabel: 'Ngày nhận lương',
      reminderTitles: { soon: 'Các khoản sắp đến hạn', overdue: 'Có khoản đã quá hạn', done: 'Đã thanh toán hết' },
      moneyUnit: 'đ',
      greeting: 'Chào Lan. Tôi có thể dự báo tiền tới kỳ lương, nhắc các khoản phải trả và tổng hợp chi tiêu giúp bạn. Bạn cần gì?',
      suggestions: SUGGESTIONS,
      replies: {
        spending: ['Chi tiêu tháng này: **{spent}**.\n\n{topList}'],
        enough: ['Đủ nhé. Số dư hiện tại **{balance}**, tới ngày lương {payday} bạn còn dư **{leftover}**.'],
        short: [
          'Với số dư **{balance}** thì tới {runOut} là hết tiền, trước ngày lương {daysBefore} ngày.\n\nBạn nên giảm các khoản chi không cố định trong những ngày tới.',
        ],
        upcoming: ['Các khoản phải trả trong 7 ngày tới:\n{upcomingList}\n\nTổng: **{upcomingTotal}**.'],
        greeting: ['Chào bạn. Tôi có thể giúp gì?'],
        fallback: [
          'Đây là bản demo, câu trả lời đang được giả lập. Bạn thử các gợi ý bên dưới nhé.',
          'Tôi chưa rõ yêu cầu. Bạn có thể hỏi về chi tiêu, số dư hoặc ghi một khoản chi.',
        ],
      },
    },
    openingBalance: 9_000_000,
    profile: {
      displayName: 'Lan',
      age: 30,
      occupation: 'Nhân viên văn phòng',
      payday: 10,
      monthlyIncome: 18_000_000,
      isDemo: true,
      writingStyle: {
        tone: 'neutral',
        addressing: 'tôi - bạn',
        usesEmoji: false,
        usesAbbreviations: false,
        avgMessageLength: 50,
        typicalPhrases: ['Cho tôi xem', 'Tổng bao nhiêu?', 'Nhắc tôi'],
      },
      recentMood: 'bình thường',
    },
    activeHours: [7, 22],
    income: { merchant: 'Công ty TNHH Bình Minh', note: 'Lương tháng' },
    contacts: [
      { contactId: 'c_lan_chunha', name: 'Lê Văn Tư', accountNumber: '3301456789', bankName: 'Ngân hàng Hoa Sen', relation: 'chủ nhà', isTrusted: true },
      { contactId: 'c_lan_me', name: 'Phạm Thị Hoa', accountNumber: '0712345098', bankName: 'Ngân hàng Sông Lam', relation: 'mẹ', isTrusted: true },
      { contactId: 'c_lan_huong', name: 'Đỗ Thu Hương', accountNumber: '5566778899', bankName: 'Ngân hàng Trúc Xanh', relation: 'đồng nghiệp', isTrusted: false },
    ],
    fixed: [
      { daysAgo: 4, hour: 9, type: 'transfer', amount: 5_000_000, category: 'bills', contactId: 'c_lan_chunha', note: 'Tiền nhà' },
      { daysAgo: 34, hour: 9, type: 'transfer', amount: 5_000_000, category: 'bills', contactId: 'c_lan_chunha', note: 'Tiền nhà' },
      { daysAgo: 3, hour: 20, type: 'transfer', amount: 2_000_000, category: 'family', contactId: 'c_lan_me', note: 'Gửi mẹ' },
      { daysAgo: 33, hour: 20, type: 'transfer', amount: 2_000_000, category: 'family', contactId: 'c_lan_me', note: 'Gửi mẹ' },
      { daysAgo: 18, hour: 19, type: 'expense', amount: 620_000, category: 'bills', merchant: 'Tiền điện', note: 'Hoá đơn điện' },
      { daysAgo: 20, hour: 19, type: 'expense', amount: 220_000, category: 'bills', merchant: 'Nhà mạng Internet', note: 'Cước internet' },
      { daysAgo: 9, hour: 12, type: 'transfer', amount: 150_000, category: 'food', contactId: 'c_lan_huong', note: 'Góp tiền ăn trưa nhóm' },
    ],
    templates: [
      { category: 'food', merchants: ['Cơm văn phòng Hạnh Phúc', 'Phở Gánh', 'Siêu thị Xanh', 'Quán Trà Chiều'], min: 35_000, max: 180_000, weight: 6 },
      { category: 'transport', merchants: ['Xe ôm công nghệ', 'Taxi công nghệ'], min: 20_000, max: 90_000, weight: 3 },
      { category: 'shopping', merchants: ['Cửa hàng thời trang Mây', 'Sàn thương mại điện tử'], min: 150_000, max: 900_000, weight: 2 },
      { category: 'entertainment', merchants: ['Rạp phim Ánh Sao', 'Phòng tập Yoga Sen'], min: 100_000, max: 350_000, weight: 1 },
      { category: 'health', merchants: ['Nhà thuốc An Tâm'], min: 60_000, max: 300_000, weight: 1 },
    ],
    randomCount: 21,
  },

  // ---------------------------------------------------------------- Cô Hà
  {
    ui: {
      userId: 'co-ha',
      initial: 'H',
      avatarClass: 'bg-amber-500',
      paydayLabel: 'Ngày nhận lương hưu',
      reminderTitles: { soon: 'Dạ cô ơi, mấy khoản sắp tới hạn ạ', overdue: 'Dạ cô ơi, có khoản đã quá hạn ạ', done: 'Dạ, cô đã đóng hết rồi ạ' },
      moneyUnit: 'đồng',
      greeting:
        'Con chào cô Hà ạ. Con là trợ lý tài chính của cô. Cô cần con xem tiền còn đủ tới kỳ lương hưu không, hay nhắc các khoản phải đóng thì cô cứ nhắn cho con nhé ạ.',
      suggestions: SUGGESTIONS,
      replies: {
        spending: [
          'Dạ, tháng này cô đã chi tổng cộng **{spent}** ạ.\n\nCon tóm tắt giúp cô như sau:\n{topList}\n\nCô cần con xem kỹ khoản nào thì cô cứ hỏi con nhé ạ.',
        ],
        enough: [
          'Dạ, hiện tại cô còn **{balance}** ạ. Số tiền này đủ tới ngày nhận lương hưu {payday}, lúc đó cô vẫn còn dư **{leftover}** ạ.',
        ],
        short: [
          'Dạ, với số dư **{balance}** thì tới ngày {runOut} là hết tiền, trước ngày nhận lương hưu {daysBefore} ngày ạ.\n\nCô nên bớt các khoản chưa cần thiết trong mấy ngày tới nhé ạ.',
        ],
        upcoming: [
          'Dạ, trong 7 ngày tới cô có các khoản phải đóng sau ạ:\n{upcomingList}\n\nTổng cộng **{upcomingTotal}** ạ. Cô cần con xem kỹ khoản nào thì cô cứ hỏi con nhé.',
        ],
        greeting: ['Dạ, con chào cô ạ. Cô cần con giúp gì ạ?'],
        fallback: [
          'Dạ, con xin lỗi cô, con chưa hiểu rõ ý cô ạ. Cô có thể bấm vào các câu gợi ý ở phía dưới để con giúp cô nhé ạ.',
          'Dạ, đây là bản thử nghiệm nên con chỉ trả lời mẫu thôi ạ. Cô thông cảm cho con nhé.',
        ],
      },
    },
    openingBalance: 2_500_000,
    profile: {
      displayName: 'Cô Hà',
      age: 55,
      occupation: 'Giáo viên đã nghỉ hưu',
      payday: 5,
      monthlyIncome: 6_500_000,
      isDemo: true,
      writingStyle: {
        tone: 'polite',
        addressing: 'con - cô',
        usesEmoji: false,
        usesAbbreviations: false,
        avgMessageLength: 70,
        typicalPhrases: ['con ơi', 'cô muốn hỏi', 'cảm ơn con nhé'],
      },
      recentMood: 'lo lắng',
    },
    activeHours: [6, 20],
    income: { merchant: 'Bảo hiểm xã hội', note: 'Lương hưu' },
    contacts: [
      { contactId: 'c_ha_hung', name: 'Nguyễn Văn Hùng', accountNumber: '2203987654', bankName: 'Ngân hàng Hoa Sen', relation: 'con trai', isTrusted: true },
      { contactId: 'c_ha_vy', name: 'Nguyễn Thảo Vy', accountNumber: '0918273645', bankName: 'Ngân hàng Sông Lam', relation: 'cháu gái', isTrusted: true },
      { contactId: 'c_ha_khanh', name: 'Phan Quốc Khánh', accountNumber: '9988776655', bankName: 'Ngân hàng Mai Vàng', relation: 'người lạ, tự xưng nhân viên ngân hàng', isTrusted: false },
    ],
    fixed: [
      { daysAgo: 25, hour: 19, type: 'income', amount: 2_000_000, category: 'income', contactId: 'c_ha_hung', note: 'Con gửi mẹ' },
      { daysAgo: 12, hour: 10, type: 'transfer', amount: 500_000, category: 'family', contactId: 'c_ha_vy', note: 'Mừng sinh nhật cháu' },
      { daysAgo: 16, hour: 9, type: 'expense', amount: 780_000, category: 'bills', merchant: 'Tiền điện nước', note: 'Hoá đơn điện nước' },
      { daysAgo: 1, hour: 15, type: 'transfer', amount: 15_000_000, category: 'other', contactId: 'c_ha_khanh', note: 'Phí xác minh tài khoản', status: 'held' },
    ],
    templates: [
      { category: 'food', merchants: ['Chợ phường', 'Tạp hoá Bình An', 'Siêu thị Xanh'], min: 60_000, max: 350_000, weight: 6, note: 'Đi chợ' },
      { category: 'health', merchants: ['Nhà thuốc An Tâm', 'Phòng khám Phúc Lành'], min: 50_000, max: 300_000, weight: 2 },
      { category: 'family', merchants: ['Đám cưới nhà hàng xóm', 'Đám giỗ họ hàng'], min: 200_000, max: 500_000, weight: 1, note: 'Hiếu hỉ' },
      { category: 'transport', merchants: ['Xe ôm'], min: 20_000, max: 60_000, weight: 1 },
      { category: 'income', merchants: ['Khách mua hàng'], min: 150_000, max: 600_000, weight: 2, note: 'Bán hàng', type: 'income' },
    ],
    randomCount: 23,
  },
];

export function buildDemoAccounts(now = new Date()): DemoAccount[] {
  return ACCOUNT_SEEDS.map((s) => buildAccount(s, now));
}

/** Dữ liệu mẫu dùng trong giao diện, sinh một lần khi tải trang. */
export const DEMO_ACCOUNTS: DemoAccount[] = buildDemoAccounts();

export const DEFAULT_ACCOUNT_ID = DEMO_ACCOUNTS[0].userId;

export function getAccount(userId: string): DemoAccount {
  return DEMO_ACCOUNTS.find((a) => a.userId === userId) ?? DEMO_ACCOUNTS[0];
}
