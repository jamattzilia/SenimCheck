"""Download public message sets from GitHub. Run: python -m src.external

The authors did not attach a licence to these files, so they are not included in this project:
the script downloads them from the original repositories, and the report must cite them.
"""
import hashlib
import json
import re
import urllib.request
from pathlib import Path

import pandas as pd

DIR = Path(__file__).resolve().parent.parent / "data/external"
RAW = "https://raw.githubusercontent.com/"
FILES = {
    # training
    "telegram.csv": "Aliem51/KZ-Spam-Detection-Dataset/dcc8db3a51436245bb7bdfc9da08c9b28d59e1e7/spam_kz_dataset.csv",
    "antifraud.csv": "china007-art/antifraud-assistant/69dbec1891538aab4459db38fa47a3b711b54c99/dataset.csv",
    # independent test only
    "saqbol.jsonl": "Valochka19/saqbol/04280eac601534aab8bda073a3d67464640372c4/saqbol-bot/eval/dataset.jsonl",
    "scamcheck.json": "abzaliito/antifraud_icore/d80ad3053d7383619c58cf603edc10424040efbf/backend/dataset/cases.json",
}
TELEGRAM_ROWS = 5000     # per class


def download():
    DIR.mkdir(parents=True, exist_ok=True)
    for name, path in FILES.items():
        print("Downloading", name)
        urllib.request.urlretrieve(RAW + path, DIR / name)


def available():
    return all((DIR / f).exists() for f in FILES)


def _telegram():
    """Russian Telegram messages. Rows of one near-duplicate family are kept once."""
    d = pd.read_csv(DIR / "telegram.csv")
    d["text"] = d.text.astype(str).str.strip()
    t = d.text.str
    d = d[t.contains("[а-яА-Я]{3}") & ~t.contains("[іїєґІЇЄҐўқғҳ]") & t.len().between(15, 400) & ~t.startswith("Subject:")].copy()
    d["key"] = [re.sub(r"[\W\d_]+", "", x.lower())[:60] for x in d.text]
    d = d.drop_duplicates("key")
    d["part"] = [int(hashlib.md5(k.encode()).hexdigest(), 16) % 100 for k in d.key]
    return d


def training_rows():
    """Telegram parts 0-69 and the synthetic Kazakhstan set of china007-art."""
    tg = _telegram()
    tg = tg[tg.part < 70]
    tg = pd.concat([tg[tg.label == y].sample(TELEGRAM_ROWS, random_state=1) for y in (1, 0)])
    af = pd.read_csv(DIR / "antifraud.csv")
    out = pd.concat([tg.assign(source="telegram", group="tg-" + tg.key), af.assign(source="antifraud", group="af-" + af.index.astype(str))])
    return out.assign(scheme="", lang="ru")[["text", "label", "scheme", "lang", "group", "source"]]


def telegram_test(n=700):
    """Parts 85-99: real messages, not used for training or for choosing settings."""
    tg = _telegram()
    tg = tg[tg.part >= 85]
    return pd.concat([tg[tg.label == y].sample(n, random_state=0) for y in (1, 0)])[["text", "label"]].reset_index(drop=True)


def independent_test():
    """Messages by the authors of SaqBol and ScamCheck KZ. The vague 'warn' class of ScamCheck is left out."""
    rows = [json.loads(x) for x in (DIR / "saqbol.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    rows = [(r["text"], int(r["label"] == "scam"), r["lang"], "SaqBol") for r in rows]
    for r in json.loads((DIR / "scamcheck.json").read_text(encoding="utf-8")):
        if r["expected_level"] != "warn":
            rows.append((r["text"], int(r["expected_level"] == "risk"), r["lang"], "ScamCheck KZ"))
    d = pd.DataFrame(rows, columns=["text", "label", "lang", "source"])
    d["lang"] = d.lang.replace({"kz": "kk", "kk-translit": "kk", "mix": "ru"})
    return d


if __name__ == "__main__":
    download()
