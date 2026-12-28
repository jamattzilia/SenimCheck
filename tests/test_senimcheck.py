from src.dataset import build
from src.links import check_link
from src.predict import SenimCheck
from src.textnorm import normalize


def test_disguised_text_becomes_the_same():
    plain = normalize("назовите код из банка")
    assert normalize("нaзoвите к о д из бaнкa") == plain
    assert normalize("наз0вите код из банка") == plain
    assert normalize("қауіпсіздік") == normalize("кауипсиздик")


def test_dates_do_not_hide_a_scam():
    scam = "Ваш счёт заблокирован, назовите код из СМС"
    for date in ["12.05", "12.05.2026", "12/05/2026", "12-05", "15:30"]:
        assert normalize(f"{scam} {date}") == normalize(scam), date
    for kept in ["8 700 123 45 67", "50 000", "код 4821", "123-45-67"]:
        assert "num" in normalize(kept) or "token" in normalize(kept), kept
    assert SenimCheck().check(scam + " до 12.05")["level"] == "high"


def test_links():
    assert check_link("https://kaspi.kz/pay")[0] == 0
    for bad in ["https://kaspi-bonus.top", "https://kaspi.kz.example.top", "http://kаspi.kz", "http://10.0.0.1/a",
                "https://kaspi.kz@evil.example", "https://haiyk.example"]:
        assert check_link(bad)[0] >= .5, bad
    m = SenimCheck()                # a link without any words is judged by the link rules alone
    assert m.check("https://kaspi.kz")["level"] == "low"
    assert m.check("https://unknown.example")["level"] == "medium"
    assert m.check("https://haiyk.example")["level"] == "high"


def test_no_translation_leak():
    d = build(copies=2, save=False)
    pair = d[d.group == "delivery-3"]
    assert set(pair.lang) >= {"ru", "kk", "en"}


def test_verdicts():
    m = SenimCheck()
    assert m.check("Ваш счёт заблокирован, назовите код из СМС и CVV")["level"] == "high"
    assert m.check("Vash schet zablokirovan, nazovite kod iz SMS")["level"] == "high"
    assert m.check("Привет, ты уже дома?")["level"] == "low"
    assert m.check("Скинь 5000 на каспи за обед")["level"] == "low"
    for odd in ["", "?", "🙂", "a" * 3000, "http://[bad"]:
        assert 0 <= m.check(odd)["risk"] <= 1
