"""SenimCheck interface. Run: streamlit run app.py"""
import html
import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src.predict import ADVICE, MODEL, SenimCheck, level

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="SenimCheck", page_icon="🛡️", layout="centered")


@st.cache_resource(show_spinner="Loading the model. The first start takes about a minute.")
def load_model():
    if not MODEL.exists():
        from src.online import ensure_model
        ensure_model()
    return SenimCheck()


EXAMPLES = {
    "Fake bank (RU)": "Служба безопасности Kaspi: на вас оформляют кредит. Срочно назовите код из СМС, чтобы отменить заявку",
    "Same, disguised": "Служба бeзoпaсности Kаspi: на вас офopмляют к р е д и т. Сpoчно нaзoвите кoд из СМС, чтобы oтменить зaявку",
    "Fake payment (KZ)": "Сатып алушы тауарыңызға ақша төледі. Алу үшін картаңызды енгізіңіз: https://olx-pay.top/kz",
    "Real bank code (KZ)": "Растау коды: 482913. Оны ешкімге, тіпті банк қызметкерлеріне де айтпаңыз",
    "Friend (RU)": "Привет! Я перевёл тебе 5 000 тг за билеты, встретимся у метро в шесть",
}
COLORS = {"high": "#c0362c", "medium": "#b26a00", "low": "#1f7a4d"}
TITLES = {"high": "High risk: this looks like a scam", "medium": "Be careful: some scam signs", "low": "Low risk"}


def highlight(text, words):
    out, pos = [], 0
    top = max((w for *_, w in words), default=0)
    for a, b, w in words:
        out.append(html.escape(text[pos:a]))
        chunk = html.escape(text[a:b])
        out.append(f'<mark style="background:rgba(192,54,44,{.12 + .4 * w / top:.2f});color:inherit;border-radius:3px;padding:1px 3px">{chunk}</mark>'
                   if top > .15 and w > max(.15, top * .25) else chunk)
        pos = b
    return "".join(out) + html.escape(text[pos:])


def show(text, language):
    r = load_model().check(text)
    color = COLORS[r["level"]]
    st.markdown(f'<div style="border:1px solid {color};border-radius:10px;padding:16px 20px;margin:8px 0 16px">'
                f'<div style="color:{color};font-size:1.35rem;font-weight:700">{TITLES[r["level"]]}</div>'
                f'<div>Risk score: <b>{r["risk"]:.0%}</b> (text {r["text_risk"]:.0%}, links {r["link_risk"]:.0%})</div></div>', unsafe_allow_html=True)
    if r["level"] != "low":
        st.markdown(f"**Closest known scheme (best guess):** {r['scheme']}")
        st.markdown("**Words that raised the risk**")
        st.markdown(f'<div style="line-height:1.9">{highlight(text, r["words"])}</div>', unsafe_allow_html=True)
    if r["tricks"]:
        st.markdown("**Disguise found**\n" + "\n".join(f"- {t}" for t in r["tricks"]))
    if r["links"]:
        st.markdown("**Links**")
        for link in r["links"]:
            st.markdown(f"`{link['url']}`\n" + "\n".join(f"- {w}" for w in link["reasons"]))
    st.markdown("**What to do**\n" + "\n".join(f"- {a}" for a in ADVICE[language][r["level"]]))


st.title("SenimCheck")
st.write("Checks messages in Kazakh, Russian and English for signs of fraud. The app does not save messages. "
         "In the online version they are sent to a server, so remove names, numbers and codes first.")
tab_one, tab_file, tab_model = st.tabs(["Check a message", "Check a file", "Model results"])

with tab_one:
    st.session_state.setdefault("message", "")
    choice = st.pills("Examples", list(EXAMPLES), key="example",
                      on_change=lambda: st.session_state.update(message=EXAMPLES.get(st.session_state.example, st.session_state.message)))
    text = st.text_area("Message", key="message", height=120, max_chars=3000, placeholder="Paste an SMS or chat message here")
    language = st.segmented_control("Advice language", list(ADVICE), default="English") or "English"
    st.button("Check message", type="primary")
    if text.strip():
        show(text, language)

with tab_file:
    st.write("Upload a CSV file with a `text` column. If there is also a `label` column (1 = scam, 0 = safe), you will see how many answers were correct.")
    file = st.file_uploader("CSV file", type="csv")
    if file:
        try:
            data = pd.read_csv(file)
        except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
            data = None
            st.error("This file could not be read. Save it as CSV in UTF-8 and upload it again.")
        if data is not None and "text" not in data:
            st.error("The file has no `text` column. Rename the column with messages to `text`.")
        elif data is not None:
            data = data.dropna(subset=["text"]).head(500).copy()
            model = load_model()
            with st.spinner("Checking messages"):
                data["risk"] = [round(model.check(str(t))["risk"], 3) for t in data.text]
            data["level"] = data.risk.map(level)
            st.write(f"{len(data)} messages checked, {(data.level == 'high').sum()} are high risk.")
            if "label" in data:
                st.write(f"Correct at the 50% threshold: {((data.risk >= .5) == (data.label == 1)).mean():.0%}")
            st.dataframe(data.sort_values("risk", ascending=False), hide_index=True)
            st.download_button("Download results", data.to_csv(index=False).encode("utf-8-sig"), "results.csv", "text/csv")

with tab_model:
    m = json.loads((ROOT / "reports/metrics.json").read_text())
    cols = {"accuracy": "Accuracy", "precision": "Precision", "recall": "Recall", "f1": "F1-score", "false_alarm_rate": "False alarms"}

    def results(rows):
        table = pd.DataFrame(rows).T[list(cols)].rename(columns=cols)
        st.dataframe(table.style.format("{:.1%}"))

    st.subheader("Independent test")
    st.write(f"{m['test']['SenimCheck']['all']['n']} Russian and Kazakh messages written by the authors of two other projects, SaqBol and ScamCheck KZ.")
    results({k: v["all"] for k, v in m["test"].items()})
    st.subheader("Real Telegram messages")
    st.write(f"{m['telegram']['SenimCheck']['n']} public Russian messages that were not used in training. Half are spam or scam.")
    results(m["telegram"])
    if "real" in m:
        st.subheader("Messages collected by our team")
        results({f"SenimCheck, {k}": v for k, v in m["real"]["SenimCheck"].items()})
    st.subheader("Resistance to disguise")
    st.image(str(ROOT / "reports/robustness.png"))
    st.image(str(ROOT / "reports/confusion_matrix.png"), width=380)
    st.info("Text model only, without link rules. Kazakh training messages are synthetic, so results on real Kazakh messages may be lower.")
