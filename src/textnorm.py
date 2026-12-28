"""Text normalisation: undo common tricks scammers use to slip past filters."""
import re
import unicodedata

URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b(?:[\w-]+\.)+[a-zа-яё][\w-]{1,}(?:/\S*)?", re.I)
PHONE_RE = re.compile(r"(?<!\w)(?:\+7|8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)")
# Dates and times: 12.05, 12.05.2026, 12/05/26, 15:30
DATE_RE = re.compile(r"(?<![\w.:/-])\d{1,2}([.:/-])\d{2}(?:\1(?:\d{4}|\d{2}))?(?![\w:/-]|\.\d)")
ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff\u00ad"))

# Latin letters that look like Cyrillic ones (and back)
LAT2CYR = str.maketrans("aceopxykmtbhiіö", "асеорхукмтвніиө".replace("і", "и"))
CYR2LAT = str.maketrans("асеорхукмтвніи", "aceopxykmtbhii")
# Kazakh letters are often typed with the nearest Russian key
KZ_FOLD = str.maketrans("әғқңөұүһі", "агкноуухи")
LEET_CYR = str.maketrans("0346", "озчб")
LEET_LAT = str.maketrans("01345@$", "oieasas")

SPACED_RE = re.compile(r"(?<!\w)(?:[^\W\d_][ .\-_*]){2,}[^\W\d_](?!\w)")
TOKEN_RE = re.compile(r"[\w@$]+")


def _fix_token(m: re.Match) -> str:
    tok = m.group(0)
    cyr = len(re.findall(r"[а-яёәғқңөұүһі]", tok))
    lat = len(re.findall(r"[a-z]", tok))
    if not cyr + lat:
        return tok
    if cyr >= lat and cyr:                       # Cyrillic word with foreign characters
        if re.search(r"[^\W\d_]\d|\d[^\W\d_]", tok) and cyr + lat >= 2:
            tok = tok.translate(LEET_CYR)
        return tok.translate(LAT2CYR)
    if cyr:                                      # Latin word with Cyrillic look-alikes
        tok = tok.translate(CYR2LAT)
    if re.search(r"[a-z][\d@$]+[a-z]", tok):
        tok = tok.translate(LEET_LAT)
    return tok


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", str(text)).translate(ZERO_WIDTH).lower()
    t = URL_RE.sub(" urltoken ", t)
    t = PHONE_RE.sub(" phonetoken ", t)
    t = DATE_RE.sub(" ", t)      # only safe templates had dates, so the model took a date as a sign of safety
    t = SPACED_RE.sub(lambda m: re.sub(r"[ .\-_*]", "", m.group(0)), t)
    t = TOKEN_RE.sub(_fix_token, t)
    t = t.translate(KZ_FOLD)
    # Amounts and codes mean different things, so keep the kind and length of a number
    t = re.sub(r"\d{1,3}(?: ?000| \d{3})+(?!\d)", " sumtoken ", t)
    t = re.sub(r"\d+", lambda m: " " + "n" * min(len(m[0]), 12) + "num ", t)
    return re.sub(r"\s+", " ", t).strip()
