"""Build data/dataset.csv from the public English corpus, templates and real messages."""
import random
import re
from pathlib import Path

import pandas as pd

from . import external

DATA = Path(__file__).resolve().parent.parent / "data"
SLOTS = {
    "bank": ["Kaspi", "Halyk", "ForteBank", "Freedom Bank", "БЦК", "Bereke Bank"],
    "name": ["Айгерим", "Данияр", "Алексей", "Мадина", "Ерлан", "Ольга"],
    "shop": ["Magnum", "Sulpak", "Технодом", "Small", "Wildberries", "Mechta"],
    "url": ["https://example.com/a1", "bit.ly/3xYz", "promo-page.example/kz", "http://site.example/login", "t.me/example_kz"],
}


def fill(template, rng):
    makers = {
        "sum": lambda: rng.choice(["{} 000", "{}000", "{} 500"]).format(rng.randint(1, 950)),
        "code": lambda: str(rng.randint(100, 999999)),
        "phone": lambda: rng.choice(["+7 700 {} {} {}", "8700{}{}{}"]).format(rng.randint(100, 999), rng.randint(10, 99), rng.randint(10, 99)),
        "date": lambda: f"{rng.randint(1, 28):02d}.{rng.randint(1, 12):02d}",
        "track": lambda: f"KZ{rng.randint(10**7, 10**8 - 1)}",
    }
    return re.sub(r"\{(\w+)\}", lambda m: makers[m[1]]() if m[1] in makers else rng.choice(SLOTS[m[1]]), template)


# English and mixed templates that repeat the meaning of a RU/KK pair (pair number inside the scheme)
SAME_AS = {
    "en": {"bank_call": [1, 2], "phishing_link": [1, 5], "delivery": [4, 3], "loan": [1, 2], "job": [1, 3], "investment": [1, 5],
           "prize": [1, 2], "government": [1, 2], "family": [1, 2], "utility": [2]},
    "mixed": {"bank_call": [3], "phishing_link": [2], "loan": [2], "government": [3], "transaction": [2], "appointment": [3],
              "utility": [5], "chat": ["m"], "study_work": ["m"]},
}


def meaning_group(df):
    """Translations of one message share a group, so they never end up on both sides of a split."""
    nth = df.groupby(["lang", "scheme"]).cumcount()
    return [f"{r.scheme}-{SAME_AS.get(r.lang, {}).get(r.scheme, [1, 2])[n] if r.lang in SAME_AS else n + 1}"
            for r, n in zip(df.itertuples(), nth)]


def load_templates(name, copies, seed):
    rng = random.Random(seed)
    df = pd.read_csv(DATA / name, sep="\t", names=["lang", "label", "scheme", "template"], quoting=3)
    df["group"] = meaning_group(df)
    rows = []
    for _, r in df.iterrows():
        for text in {fill(r.template, rng): 0 for _ in range(copies)}:
            rows.append((text, r.label, r.scheme, r.lang, r.group, "synthetic"))
    return pd.DataFrame(rows, columns=["text", "label", "scheme", "lang", "group", "source"])


def build(copies=8, seed=42, save=True):
    en = pd.read_csv(DATA / "sms_spam_collection.tsv", sep="\t", names=["cls", "text"], quoting=3)
    en["key"] = en.text.str.lower().str.replace(r"\d+", "0", regex=True).str.replace(r"\W+", " ", regex=True).str.strip()
    raw = len(en)
    en = en.drop_duplicates("key")
    en = pd.DataFrame({"text": en.text, "label": (en.cls == "spam").astype(int), "scheme": "", "lang": "en",
                       "group": ["uci-" + k for k in en.key], "source": "public"})
    parts = [en, load_templates("templates.tsv", copies, seed)]
    if external.available():
        parts.append(external.training_rows())
    else:
        print("External data not found. Run: python -m src.external")
    df = pd.concat(parts, ignore_index=True)
    if save:
        df.to_csv(DATA / "dataset.csv", index=False)
    print(f"Public corpus: {raw} rows, {raw - len(en)} near-duplicates removed")
    return df


def holdout(name):
    """dev_set.tsv: messages used while improving the model."""
    return load_templates(name, 1, 7)


def real_messages():
    """Messages collected by the team. They are only used for testing."""
    return pd.read_csv(DATA / "real_messages.tsv", sep="\t", quoting=3)


if __name__ == "__main__":
    d = build()
    print(d.groupby(["source", "lang", "label"]).size())
