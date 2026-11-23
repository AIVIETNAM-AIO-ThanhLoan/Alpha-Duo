import type { Persona } from '../types';

export const PERSONAS: Persona[] = [
  {
    id: 'minh',
    name: 'Minh',
    age: 20,
    job: 'Sinh viên',
    initial: 'M',
    avatarClass: 'bg-sky-500',
    balance: 1_850_000,
    payday: 10,
    paydayLabel: 'Nhận trợ cấp',
    spentThisMonth: 2_340_000,
    greeting:
      'Yo Minh! 👋 Mình là trợ lý ví của bạn nè. Hỏi mình chi tiêu tháng này, ghi khoản mới hay chụp bill gửi mình đọc giùm cũng đc luôn 😎',
    suggestions: ['Tháng này tôi tiêu bao nhiêu?', 'Ghi giúp: cafe 35k', 'Còn đủ tiền tới lương không?', 'Đọc hoá đơn giúp tôi'],
    replies: {
      spending: [
        'Tháng này bạn đã chi **2.340.000đ** rồi đó 😅\n\nTop khoản chi:\n- **Ăn uống:** 1.120.000đ 🍜\n- **Trà sữa/cafe:** 480.000đ 🧋\n- **Đi lại:** 310.000đ 🛵\n- **Khác:** 430.000đ\n\nTrà sữa hơi căng nha bro, thử giảm 2 ly/tuần xem sao 😉',
      ],
      record: [
        'Okela, đã ghi **cafe 35.000đ** vào mục *Ăn uống* ☕✅\n\nHôm nay bạn tiêu tổng cộng 120k rồi nha, vẫn trong hạn mức 👍',
      ],
      enough: [
        'Còn **1.850.000đ**, 12 ngày nữa mới có trợ cấp 🤔\n\nTức là mỗi ngày tiêu tối đa khoảng **154k** thôi nha. Hơi sát á, bớt order đồ ăn đêm là ổn liền 🙏',
      ],
      receipt: [
        'Ok gửi mình ảnh hoá đơn đi, bấm nút 📎 bên trái ô chat để chọn ảnh hoặc chụp luôn nha 📸',
      ],
      image: [
        'Đã nhận ảnh rồi nè 📸 (bản demo nên mình đọc giả lập thôi nha)\n\n- **Cửa hàng:** Quán Trà Chiều\n- **Tổng:** 65.000đ\n- **Mục:** Ăn uống 🧋\n\nMình ghi luôn vô sổ nha? 😄',
      ],
      greeting: ['Hello hello 👋 Cần gì cứ hỏi mình nha!'],
      fallback: [
        'Hmm mình chưa hiểu lắm 😅 Bạn thử hỏi kiểu "tháng này tiêu bao nhiêu" hay "ghi giúp: cơm 40k" xem!',
        'Đây là bản demo nên mình trả lời giả lập thôi nè 🤖 Bấm mấy gợi ý bên dưới thử đi!',
      ],
    },
  },
  {
    id: 'lan',
    name: 'Lan',
    age: 30,
    job: 'Nhân viên văn phòng',
    initial: 'L',
    avatarClass: 'bg-emerald-500',
    balance: 12_400_000,
    payday: 5,
    paydayLabel: 'Ngày nhận lương',
    spentThisMonth: 9_750_000,
    greeting:
      'Chào Lan. Tôi có thể tổng hợp chi tiêu, ghi khoản chi mới và đọc hoá đơn giúp bạn. Bạn cần gì?',
    suggestions: ['Tháng này tôi tiêu bao nhiêu?', 'Ghi giúp: cafe 35k', 'Còn đủ tiền tới lương không?', 'Đọc hoá đơn giúp tôi'],
    replies: {
      spending: [
        'Chi tiêu tháng này: **9.750.000đ** (≈ 65% thu nhập).\n\n- **Nhà ở:** 4.500.000đ\n- **Ăn uống:** 2.800.000đ\n- **Đi lại:** 950.000đ\n- **Mua sắm:** 1.500.000đ\n\nMua sắm tăng 20% so với tháng trước.',
      ],
      record: ['Đã ghi: **Cafe – 35.000đ** (Ăn uống). Tổng chi hôm nay: 185.000đ.'],
      enough: [
        'Số dư: **12.400.000đ**. Còn 12 ngày tới ngày lương.\n\nNgân sách an toàn: **~1.030.000đ/ngày**. Bạn đủ chi, kể cả khoản điện nước dự kiến 1.200.000đ.',
      ],
      receipt: ['Bạn gửi ảnh hoá đơn bằng nút đính kèm (📎) cạnh ô nhập nhé.'],
      image: [
        'Kết quả đọc hoá đơn (giả lập):\n\n- **Cửa hàng:** Siêu thị Xanh\n- **Tổng:** 486.000đ\n- **Mục:** Đi chợ\n\nXác nhận ghi khoản này?',
      ],
      greeting: ['Chào bạn. Tôi có thể giúp gì?'],
      fallback: [
        'Đây là bản demo, câu trả lời đang được giả lập. Bạn thử các gợi ý bên dưới nhé.',
        'Tôi chưa rõ yêu cầu. Bạn có thể hỏi về chi tiêu, số dư hoặc ghi một khoản chi.',
      ],
    },
  },
  {
    id: 'ha',
    name: 'Cô Hà',
    age: 55,
    job: 'Nội trợ, buôn bán nhỏ',
    initial: 'H',
    avatarClass: 'bg-amber-500',
    balance: 6_200_000,
    payday: 1,
    paydayLabel: 'Ngày nhận lương hưu',
    spentThisMonth: 4_100_000,
    greeting:
      'Con chào cô Hà ạ. Con là trợ lý tài chính của cô. Cô cần con xem giúp tiền chi tiêu, ghi lại khoản mua bán hay đọc hoá đơn thì cô cứ nhắn cho con nhé ạ.',
    suggestions: ['Tháng này tôi tiêu bao nhiêu?', 'Ghi giúp: cafe 35k', 'Còn đủ tiền tới lương không?', 'Đọc hoá đơn giúp tôi'],
    replies: {
      spending: [
        'Dạ, tháng này cô đã chi tổng cộng **4.100.000 đồng** ạ.\n\nCon tóm tắt giúp cô như sau:\n- **Đi chợ, ăn uống:** 2.200.000 đồng\n- **Điện, nước, internet:** 850.000 đồng\n- **Thuốc men:** 600.000 đồng\n- **Hiếu hỉ:** 450.000 đồng\n\nNhìn chung cô chi tiêu rất hợp lý ạ.',
      ],
      record: [
        'Dạ, con đã ghi lại khoản **cà phê 35.000 đồng** vào mục ăn uống cho cô rồi ạ. Cô cần ghi thêm khoản nào nữa thì cô cứ nhắn con nhé.',
      ],
      enough: [
        'Dạ, hiện tại cô còn **6.200.000 đồng**, và còn khoảng 8 ngày nữa là tới ngày nhận lương hưu ạ.\n\nNhư vậy mỗi ngày cô có thể chi khoảng **775.000 đồng** mà vẫn yên tâm ạ. Cô hoàn toàn đủ tiền tới kỳ lương ạ.',
      ],
      receipt: [
        'Dạ, cô bấm vào nút hình kẹp giấy (📎) ở bên trái ô nhập chữ, rồi chọn "Chụp ảnh" để chụp hoá đơn gửi con nhé ạ.',
      ],
      image: [
        'Dạ, con đã nhận được ảnh của cô ạ. (Đây là bản thử nên con đọc giả lập thôi ạ.)\n\n- **Cửa hàng:** Tạp hoá Bình An\n- **Tổng tiền:** 215.000 đồng\n- **Mục:** Đi chợ\n\nCô có muốn con ghi khoản này vào sổ không ạ?',
      ],
      greeting: ['Dạ, con chào cô ạ. Cô cần con giúp gì ạ?'],
      fallback: [
        'Dạ, con xin lỗi cô, con chưa hiểu rõ ý cô ạ. Cô có thể bấm vào các câu gợi ý ở phía dưới để con giúp cô nhé ạ.',
        'Dạ, đây là bản thử nghiệm nên con chỉ trả lời mẫu thôi ạ. Cô thông cảm cho con nhé.',
      ],
    },
  },
];

export const DEFAULT_PERSONA_ID = PERSONAS[0].id;

export function getPersona(id: string): Persona {
  return PERSONAS.find((p) => p.id === id) ?? PERSONAS[0];
}
