"""Evasion tricks used for training augmentation and for the robustness test."""
import random
import re

CYR2LAT = dict(zip("асеорхкмт", "aceopxkmt"))
LAT2CYR = {v: k for k, v in CYR2LAT.items()}
KZ = str.maketrans("әғқңөұүһіӘҒҚҢӨҰҮҺІ", "агкноуухиАГКНОУУХИ")
TRANSLIT = {
    "а": "a", "ә": "a", "б": "b", "в": "v", "г": "g", "ғ": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k", "қ": "k", "л": "l", "м": "m", "н": "n",
    "ң": "n", "о": "o", "ө": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ұ": "u",
    "ү": "u", "ф": "f", "х": "h", "һ": "h", "ц": "c", "ч": "ch", "ш": "sh", "щ": "sh",
    "ъ": "", "ы": "y", "і": "i", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}
LEET = {"о": "0", "з": "3", "ч": "4", "o": "0", "e": "3", "i": "1"}


def _words(text, fn, rng, p):
    out = []
    for w in re.split(r"(\s+)", text):
        safe = len(w) > 3 and "." not in w.strip(".") and not any(c.isdigit() for c in w)
        out.append(fn(w) if safe and rng.random() < p else w)
    return "".join(out)


def homoglyph(text, rng):
    return _words(text, lambda w: "".join(CYR2LAT.get(c, LAT2CYR.get(c, c)) if rng.random() < .5 else c for c in w), rng, .6)


def kz_letters(text, rng):
    return text.translate(KZ)


def latin(text, rng):
    parts = re.split(r"(\S*[a-zA-Z]\S*)", text)
    return "".join(p if i % 2 else "".join(TRANSLIT.get(c.lower(), c) for c in p) for i, p in enumerate(parts))


def spacing(text, rng):
    return _words(text, lambda w: " ".join(w) if w.isalpha() else w, rng, .3)


def leet(text, rng):
    return _words(text, lambda w: w[0] + "".join(LEET.get(c, c) for c in w[1:]), rng, .6)


def typos(text, rng):
    def swap(w):
        i = rng.randrange(1, len(w) - 1)
        return w[:i] + w[i + 1] + w[i] + w[i + 2:]
    return _words(text, swap, rng, .4)


ATTACKS = {"homoglyph": homoglyph, "kz_letters": kz_letters, "latin": latin,
           "spacing": spacing, "leet": leet, "typos": typos}
# leet and typos are kept out of training, so they test unseen tricks
TRAIN_ATTACKS = ["homoglyph", "kz_letters", "latin", "spacing"]


def add_number(text, rng):
    """Add a request or code number, so that a number alone is not a sign of a safe bank message."""
    number = rng.choice(["Код {}", "№ {}", "Заявка {}", "{}", "Өтінім {}", "ID {}"]).format(rng.randint(1000, 999999))
    return f"{text}. {number}" if rng.random() < .5 else f"{number}. {text}"


def augment(text, rng):
    return ATTACKS[rng.choice(TRAIN_ATTACKS)](text, rng)
