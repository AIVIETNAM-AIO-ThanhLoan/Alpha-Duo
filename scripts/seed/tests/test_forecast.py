from datetime import date

from ..forecast import forecast


def test_forecast_formula_on_small_case() -> None:
    today = date(2026, 1, 10)
    profile = {"balance": 100_000, "payday": 15}
    recurring = [
        {
            "recurId": "a",
            "name": "A",
            "amount": 50_000,
            "cycle": "monthly",
            "dueDay": 12,
        }
    ]
    txs = [
        {
            "type": "expense",
            "amount": 280_000,
            "occurredAt": "2026-01-09T10:00:00+07:00",
        },
        {
            "type": "expense",
            "amount": 999_000,
            "occurredAt": "2026-01-10T10:00:00+07:00",
        },
        {
            "type": "expense",
            "amount": 50_000,
            "occurredAt": "2026-01-05T10:00:00+07:00",
            "recurId": "a",
        },
    ]
    f = forecast(profile, recurring, txs, today)
    assert f.daily_variable == 10_000
    assert f.next_payday == date(2026, 1, 15)
    # 11: -10k -> 90k; 12: -60k -> 30k; 13: -10k -> 20k; 14: -10k -> 10k; 15: -10k -> 0
    assert f.run_out_date is None and f.shortfall_at_payday == 0
    assert [u["dueDate"] for u in f.upcoming] == ["2026-01-12"]
