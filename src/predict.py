"""Combine the ML model, link rules and explanations into one verdict."""
import re
from pathlib import Path

import joblib
import numpy as np

from .links import check_text, link_official
from .textnorm import SPACED_RE, URL_RE, ZERO_WIDTH

MODEL = Path(__file__).resolve().parent.parent / "models/senimcheck.joblib"
HIGH, MEDIUM = .65, .35

SCHEMES = {
    "bank_call": "Fake bank or operator employee", "phishing_link": "Phishing link or account theft",
    "delivery": "Fake delivery or marketplace payment", "loan": "Loan with an upfront payment",
    "job": "Fake job or card rental", "investment": "Fake investment", "prize": "Fake prize or compensation",
    "government": "Fake police or government", "family": "Fake relative or boss in trouble",
}
ADVICE = {
    "English": {
        "high": ["Do not reply, pay or open links.", "Never share SMS codes, CVV or passwords.", "Call the organization using the number on its official site or on your card."],
        "medium": ["Do not rush. Check with the sender through another channel.", "Open the official app or site yourself instead of using the link."],
        "low": ["No strong scam signs found. Still, never share codes or card details."]},
    "Русский": {
        "high": ["Не отвечайте, не платите и не открывайте ссылки.", "Никому не сообщайте коды из СМС, CVV и пароли.", "Позвоните в организацию по номеру с официального сайта или с вашей карты."],
        "medium": ["Не спешите. Уточните у отправителя другим способом.", "Откройте официальное приложение или сайт сами, а не по ссылке."],
        "low": ["Явных признаков мошенничества нет. Но никогда не сообщайте коды и данные карты."]},
    "Қазақша": {
        "high": ["Жауап бермеңіз, ақша төлемеңіз, сілтемелерді ашпаңыз.", "СМС кодтарын, CVV мен құпиясөздерді ешкімге айтпаңыз.", "Ұйымға ресми сайтындағы немесе картаңыздағы нөмір арқылы хабарласыңыз."],
        "medium": ["Асықпаңыз. Жіберушіден басқа жолмен анықтап алыңыз.", "Сілтемемен емес, ресми қосымшаны немесе сайтты өзіңіз ашыңыз."],
        "low": ["Алаяқтықтың айқын белгілері табылмады. Дегенмен кодтар мен карта деректерін ешкімге айтпаңыз."]},
}


def level(p):
    return "high" if p >= HIGH else "medium" if p >= MEDIUM else "low"


def find_tricks(text):
    body = URL_RE.sub(" ", text)
    out = []
    mixed = [w for w in re.findall(r"[^\W\d_]+", body) if re.search(r"[a-zA-Z]", w) and re.search(r"[а-яёәғқңөұүһіА-ЯЁӘҒҚҢӨҰҮҺІ]", w)]
    if mixed:
        out.append("Latin and Cyrillic letters are mixed inside a word: " + ", ".join(mixed[:3]))
    if SPACED_RE.search(body):
        out.append("Words are split with spaces or dots between letters")
    if any(chr(c) in text for c in ZERO_WIDTH):
        out.append("The text contains invisible characters")
    return out


class SenimCheck:
    def __init__(self, path=MODEL):
        bundle = joblib.load(path)
        self.risk, self.scheme = bundle["risk"], bundle["scheme"]

    def text_risk(self, texts):
        return self.risk.predict_proba(list(texts))[:, 1]

    def explain(self, text):
        """Remove each word in turn and measure how much the score (log-odds) falls."""
        spans = [m.span() for m in re.finditer(r"\S+", text)][:120]
        if len(spans) < 2:
            return []
        variants = [text] + [text[:a] + " " + text[b:] for a, b in spans]
        s = self.risk.decision_function(variants)
        return [(a, b, float(s[0] - x)) for (a, b), x in zip(spans, s[1:])]

    def check(self, text):
        p_text = float(self.text_risk([text])[0])
        links = check_text(text)
        p_link = max((x["risk"] for x in links), default=0.0)
        if links and not re.search(r"\w", URL_RE.sub(" ", text)):
            # Only links and no words: the text model has nothing to read, so the link rules decide
            p_text = 0.0 if all(link_official(x["url"]) for x in links) else MEDIUM
        p = 1 - (1 - p_text) * (1 - p_link)      # either signal alone can raise the risk
        probs = self.scheme.predict_proba([text])[0]
        return {"risk": p, "text_risk": p_text, "link_risk": p_link, "level": level(p), "links": links,
                "scheme": SCHEMES[self.scheme.classes_[int(np.argmax(probs))]], "scheme_probability": float(probs.max()),
                "words": self.explain(text), "tricks": find_tricks(text)}
