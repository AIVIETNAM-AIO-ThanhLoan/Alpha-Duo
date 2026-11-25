"""Định nghĩa 3 tài khoản mẫu: hồ sơ, khoản cố định, thói quen chi tiêu, đoạn chat.

Số tiền là số nguyên đồng. Danh mục dùng mã giống `src/data/categories.ts`.
"""

from dataclasses import dataclass
from typing import Literal

CATEGORY_IDS = (
    "food",
    "transport",
    "shopping",
    "bills",
    "entertainment",
    "health",
    "family",
    "income",
    "other",
)

Role = Literal["user", "assistant"]


@dataclass(frozen=True)
class Recurring:
    recur_id: str
    name: str
    amount: int
    category: str
    cycle: Literal["monthly", "weekly"]
    due_day: int | None = None
    # Quy ước Python: thứ Hai = 0, ..., Chủ nhật = 6.
    due_weekday: int | None = None
    # Ngày đến hạn lấy theo ngày mai lúc chạy, để kịch bản "đến hạn ngày mai" luôn đúng.
    due_tomorrow: bool = False


@dataclass(frozen=True)
class SpendHabit:
    category: str
    merchants: tuple[str, ...]
    min_amount: int
    max_amount: int
    weight: int
    hours: tuple[int, int]
    note: str | None = None
    weekend_only: bool = False


@dataclass(frozen=True)
class OneOff:
    """Khoản chi lớn một lần, đặt 35 ngày trước để số dư đầu kỳ không âm."""

    category: str
    merchant: str
    note: str


@dataclass(frozen=True)
class Scenario:
    kind: Literal["run_out", "surplus"]
    days_before_payday: int = 0
    surplus: int = 0


@dataclass(frozen=True)
class Persona:
    user_id: str
    display_name: str
    age: int
    occupation: str
    payday: int
    monthly_income: int
    income_merchant: str
    income_note: str
    tone: Literal["casual", "neutral", "polite"]
    addressing: str
    uses_emoji: bool
    uses_abbreviations: bool
    typical_phrases: tuple[str, ...]
    recent_mood: str
    recurring: tuple[Recurring, ...]
    habits: tuple[SpendHabit, ...]
    scenario: Scenario
    min_opening_balance: int
    one_off: OneOff
    conversation_title: str
    chat_hour: int
    conversation: tuple[tuple[Role, str], ...]
    # Lần đến hạn gần nhất (trước hôm nay) của các khoản này bị bỏ trả, thành nhắc quá hạn.
    overdue_recur_ids: tuple[str, ...] = ()


MINH = Persona(
    user_id="minh",
    display_name="Minh",
    age=20,
    occupation="Sinh viên",
    payday=5,
    monthly_income=4_500_000,
    income_merchant="Gia đình gửi + lương làm thêm",
    income_note="Tiền tháng",
    tone="casual",
    addressing="mình - bạn",
    uses_emoji=True,
    uses_abbreviations=True,
    typical_phrases=("ck", "k", "đc", "ko", "cháy túi r"),
    recent_mood="hơi lo",
    recurring=(
        Recurring("rent", "Tiền trọ", 1_800_000, "bills", "monthly", due_day=3),
        Recurring("wifi", "Wifi chia phòng", 100_000, "bills", "monthly", due_day=10),
        Recurring(
            "music", "Gói nhạc chia", 45_000, "entertainment", "monthly", due_day=15
        ),
        Recurring("fuel", "Xăng xe", 100_000, "transport", "weekly", due_weekday=0),
    ),
    habits=(
        SpendHabit(
            "food",
            ("Quán Trà Chiều", "Trà sữa Mây"),
            30_000,
            60_000,
            5,
            (14, 23),
            "Trà sữa",
        ),
        SpendHabit(
            "food",
            ("Cơm bình dân Cô Ba", "Căng tin trường"),
            25_000,
            45_000,
            5,
            (11, 13),
        ),
        SpendHabit(
            "food",
            ("Bánh tráng nướng đầu hẻm", "Mì cay Đêm"),
            40_000,
            90_000,
            4,
            (21, 23),
            "Ăn khuya",
        ),
        SpendHabit(
            "entertainment",
            ("Nạp game", "Quán net Pro"),
            150_000,
            400_000,
            5,
            (20, 23),
            "Game",
        ),
        SpendHabit(
            "shopping",
            ("Cửa hàng tiện lợi 24h", "Shop quần áo Teen"),
            100_000,
            500_000,
            4,
            (15, 23),
        ),
        SpendHabit("transport", ("Xe ôm công nghệ",), 15_000, 40_000, 1, (7, 22)),
    ),
    scenario=Scenario("run_out", days_before_payday=6),
    min_opening_balance=200_000,
    one_off=OneOff("shopping", "Shop giày Sneaker", "Mua giày mới"),
    conversation_title="Tiền tháng này",
    chat_hour=23,
    conversation=(
        ("user", "ê còn bn tiền v 😭 tháng này cháy túi r"),
        (
            "assistant",
            "Ơ kìa, ví đang kêu cứu nè 🥲 Khoản to nhất sắp tới là tiền trọ ngày 3, nhớ chừa ra trước nha bro.",
        ),
        ("user", "trà sữa tuần này hơi nhiều thật 🧋 mà k nhịn đc"),
        (
            "assistant",
            "Hiểu mà, trà sữa là chân ái 😆 Kèo này nha: tuần này 2 ly thôi, ly thứ 3 để dành ăn mừng lúc có tiền tháng.",
        ),
        ("user", "ok nhắc t ck tiền wifi cho thằng Tuấn vs, quên mất r"),
        (
            "assistant",
            "Okela, đã ghim nhắc rồi đó 📌 Wifi 100k vẫn đang chờ bạn chuyển, xong nhớ bấm 'Đã trả' để mình gạch đi nha.",
        ),
        ("user", "thx bro 🙏 ngủ đây"),
    ),
    overdue_recur_ids=("wifi",),
)

LAN = Persona(
    user_id="lan",
    display_name="Lan",
    age=30,
    occupation="Nhân viên văn phòng",
    payday=10,
    monthly_income=18_000_000,
    income_merchant="Công ty TNHH Bình Minh",
    income_note="Lương tháng",
    tone="neutral",
    addressing="tôi - bạn",
    uses_emoji=False,
    uses_abbreviations=False,
    typical_phrases=("Cho tôi xem", "Nhắc tôi", "Ok. Cảm ơn."),
    recent_mood="bình thường",
    recurring=(
        Recurring("rent", "Thuê nhà", 6_000_000, "bills", "monthly", due_day=5),
        Recurring("utilities", "Điện nước", 800_000, "bills", "monthly", due_day=12),
        Recurring(
            "car-loan", "Trả góp xe", 1_500_000, "transport", "monthly", due_day=20
        ),
        Recurring("gym", "Phòng gym", 400_000, "health", "monthly", due_day=1),
        Recurring("insurance", "Bảo hiểm", 700_000, "other", "monthly", due_day=25),
    ),
    habits=(
        SpendHabit(
            "food",
            ("Cà phê Sáng", "Quán Trà Chiều"),
            35_000,
            65_000,
            6,
            (7, 9),
            "Cà phê sáng",
        ),
        SpendHabit(
            "food", ("Cơm văn phòng Hạnh Phúc", "Phở Gánh"), 45_000, 90_000, 4, (11, 13)
        ),
        SpendHabit("transport", ("Xe công nghệ",), 35_000, 150_000, 4, (7, 21)),
        SpendHabit(
            "shopping",
            ("Cửa hàng thời trang Mây", "Siêu thị Xanh", "Sàn thương mại điện tử"),
            600_000,
            3_000_000,
            6,
            (10, 20),
            "Mua sắm cuối tuần",
            weekend_only=True,
        ),
        SpendHabit(
            "entertainment",
            ("Rạp phim Ánh Sao", "Nhà hàng Lẩu Nấm"),
            300_000,
            1_200_000,
            3,
            (18, 22),
        ),
    ),
    scenario=Scenario("surplus", surplus=2_000_000),
    min_opening_balance=2_000_000,
    one_off=OneOff("shopping", "Cửa hàng điện máy Sao Việt", "Mua máy lọc không khí"),
    conversation_title="Lịch thanh toán",
    chat_hour=12,
    conversation=(
        ("user", "Nhắc tôi đóng bảo hiểm ngày 25."),
        (
            "assistant",
            "Chốt đơn! 📌 Ngày 25 hằng tháng mình nhắc bạn đóng bảo hiểm 700k nha.",
        ),
        ("user", "Tiền nhà tháng sau vẫn 6 triệu."),
        (
            "assistant",
            "Ok, vẫn 6 triệu vào ngày 5. Khoản này sát ngày lương nên chừa sẵn nha, đừng để tới nơi mới giật mình.",
        ),
        ("user", "Cuối tuần này tôi định mua ít đồ."),
        (
            "assistant",
            "Được luôn, nhưng đặt trần trước cho chắc. Giữ cuối tuần này dưới 1 triệu là vẫn thảnh thơi tới lương.",
        ),
        ("user", "Ok. Cảm ơn."),
    ),
)

CO_HA = Persona(
    user_id="co-ha",
    display_name="Cô Hà",
    age=55,
    occupation="Giáo viên đã nghỉ hưu",
    payday=5,
    monthly_income=6_500_000,
    income_merchant="Bảo hiểm xã hội",
    income_note="Lương hưu",
    tone="polite",
    addressing="con - cô",
    uses_emoji=False,
    uses_abbreviations=False,
    typical_phrases=("Con ơi", "cô muốn hỏi", "cô cảm ơn con"),
    recent_mood="lo lắng",
    recurring=(
        Recurring("electricity", "Tiền điện", 600_000, "bills", "monthly", due_day=8),
        Recurring("water", "Tiền nước", 120_000, "bills", "monthly", due_day=9),
        Recurring(
            "medicine",
            "Thuốc huyết áp",
            450_000,
            "health",
            "monthly",
            due_tomorrow=True,
        ),
        Recurring(
            "tuition", "Gửi cháu học phí", 1_500_000, "family", "monthly", due_day=1
        ),
        Recurring("market", "Đi chợ", 350_000, "food", "weekly", due_weekday=5),
    ),
    habits=(
        SpendHabit(
            "food",
            ("Chợ phường", "Tạp hoá Bình An"),
            50_000,
            200_000,
            5,
            (6, 9),
            "Đi chợ thêm",
        ),
        SpendHabit(
            "food",
            ("Hàng xôi đầu ngõ", "Bánh cuốn Bà Tư"),
            20_000,
            40_000,
            3,
            (6, 8),
            "Quà sáng",
        ),
        SpendHabit(
            "health", ("Nhà thuốc An Tâm",), 50_000, 250_000, 2, (8, 17), "Thuốc bổ"
        ),
        SpendHabit(
            "family",
            ("Biếu họ hàng", "Đám giỗ", "Mừng cưới"),
            200_000,
            500_000,
            2,
            (9, 19),
        ),
        SpendHabit("transport", ("Xe ôm",), 20_000, 50_000, 1, (7, 17)),
    ),
    scenario=Scenario("surplus", surplus=200_000),
    min_opening_balance=1_000_000,
    one_off=OneOff("family", "Sửa mái hiên", "Thợ sửa nhà"),
    conversation_title="Hỏi các khoản phải đóng",
    chat_hour=8,
    conversation=(
        (
            "user",
            "Con ơi, cô muốn hỏi tiền thuốc huyết áp của cô sắp đến hạn chưa con?",
        ),
        (
            "assistant",
            "Dạ con chào cô ạ! Tiền thuốc huyết áp của cô sắp đến hạn rồi đó cô 💊 Con đã ghi nhắc, tới hôm đó con báo cô liền nha.",
        ),
        (
            "user",
            "Cô cảm ơn con. Trong tháng cô còn phải đóng những khoản nào nữa hả con?",
        ),
        (
            "assistant",
            "Dạ, cô có tiền điện ngày 8, tiền nước ngày 9, gửi cháu học phí ngày 1, còn đi chợ thì thứ Bảy hằng tuần ạ. Con nhắc trước từng khoản, cô khỏi lo quên nha.",
        ),
        ("user", "Dạo này cô thấy tiêu hơi nhiều, cô hơi lo."),
        (
            "assistant",
            "Dạ cô đừng lo quá ạ. Tiền của cô đang hơi sát nhưng vẫn kịp tới kỳ lương hưu. Có khoản nào bất thường con báo sớm cho cô nha.",
        ),
        ("user", "Ừ, cô cảm ơn con nhiều nhé."),
        ("assistant", "Dạ con cảm ơn cô ạ. Cô giữ gìn sức khoẻ nha cô!"),
    ),
)

PERSONAS: tuple[Persona, ...] = (MINH, LAN, CO_HA)
