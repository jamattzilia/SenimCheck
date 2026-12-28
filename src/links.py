"""Rule-based link check. It works offline and never opens the link."""
import re
from urllib.parse import urlsplit

from .textnorm import URL_RE

# Review this list before real use
OFFICIAL = {"kaspi": ["kaspi.kz"], "halyk": ["halykbank.kz"], "homebank": ["homebank.kz"], "egov": ["egov.kz"],
            "forte": ["forte.kz"], "bcc": ["bcc.kz"], "olx": ["olx.kz"], "krisha": ["krisha.kz"],
            "kolesa": ["kolesa.kz"], "qazpost": ["post.kz"], "kazpost": ["post.kz"], "telegram": ["telegram.org"]}
ALL_OFFICIAL = {d for ds in OFFICIAL.values() for d in ds}
SHORTENERS = {"bit.ly", "tinyurl.com", "t.ly", "is.gd", "cutt.ly", "clck.ru", "goo.su", "rb.gy"}
RISKY_TLD = {"top", "xyz", "click", "icu", "buzz", "cfd", "sbs", "tk", "ml", "ga", "cf", "gq", "shop", "site", "online", "live"}


def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def link_official(url):
    return check_link(url)[1][0].endswith("official domains")


def check_link(url):
    """Return (risk 0..1, reasons)."""
    try:
        parts = urlsplit(url if "://" in url else "http://" + url)
        host = (parts.hostname or "").rstrip(".")
    except ValueError:
        return .8, ["The address is malformed"]
    labels = host.split(".")
    root = ".".join(labels[-2:])
    if root in ALL_OFFICIAL and "@" not in parts.netloc:
        return 0.0, [f"{root} is on the list of official domains"]
    score, why = 0.0, []

    def add(points, reason):
        nonlocal score
        score += points
        why.append(reason)

    if "@" in parts.netloc:
        add(.6, "The address hides the real site after an @ sign")
    if re.fullmatch(r"[\d.]+", host):
        add(.6, "The link uses an IP address instead of a site name")
    if not host.isascii() or "xn--" in host:
        add(.6, "The site name contains look-alike characters from another alphabet")
    words = [w for w in re.split(r"[.\-_]", ".".join(labels[:-1])) if w]
    ascii_words = [w.translate(str.maketrans("0135", "oies")) for w in words]
    for brand, domains in OFFICIAL.items():
        if any(brand == w or (len(brand) >= 5 and brand in w) for w in words):
            add(.7, f"Uses the name '{brand}', but the official site is {domains[0]}")
            break
        if len(brand) >= 5 and any(edit_distance(w, brand) == 1 or (w == brand and w not in words) for w in ascii_words):
            add(.7, f"The site name imitates '{brand}' ({domains[0]})")
            break
    if root in SHORTENERS:
        add(.35, "A link shortener hides the final address")
    if labels[-1] in RISKY_TLD:
        add(.3, f"The .{labels[-1]} zone is often used for throwaway sites")
    if parts.scheme == "http" and url.lower().startswith("http://"):
        add(.1, "The connection is not encrypted (http)")
    return min(score, .99), why or ["No known warning signs, but the site is not on the official list"]


def check_text(text):
    out = []
    for m in URL_RE.finditer(text):
        url = m.group(0).rstrip(".,;:!?)")
        risk, why = check_link(url)
        out.append({"url": url, "risk": risk, "reasons": why})
    return out
