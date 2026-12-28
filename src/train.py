"""Train and evaluate all models. Run: python -m src.train"""
import json
import random
import sys
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline, make_union

from .attacks import ATTACKS, add_number, augment, latin
from . import external
from .dataset import build, holdout, real_messages
from .textnorm import normalize

ROOT = Path(__file__).resolve().parent.parent
SEED = 42


def word_tfidf(**kw):
    return TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True, **kw)


def char_tfidf(**kw):
    return TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, max_features=120_000, sublinear_tf=True, **kw)


def lr(C=5):
    return LogisticRegression(C=C, max_iter=2000)


# name -> (pipeline factory, train on augmented data?)
MODELS = {
    "Naive Bayes, words": (lambda: make_pipeline(word_tfidf(), MultinomialNB(alpha=.1)), False),
    "Logistic Regression, words": (lambda: make_pipeline(word_tfidf(), lr()), False),
    "Logistic Regression, characters": (lambda: make_pipeline(char_tfidf(), lr()), False),
    "SenimCheck": (lambda: make_pipeline(make_union(word_tfidf(preprocessor=normalize), char_tfidf(preprocessor=normalize)), lr(10)), True),
}
MAIN = "SenimCheck"


EXTRA_WEIGHT = {"telegram": .15, "antifraud": 1}     # chosen on the development data


def weights(df):
    """Every (language, class) pair gets the same total weight, added sets get EXTRA_WEIGHT of that."""
    origin = df.source.where(df.source.isin(list(EXTRA_WEIGHT)), "base")
    cells = [origin, df.lang, df.label]
    n = df.groupby(cells).text.transform("size")
    base = origin == "base"
    unit = base.sum() / df[base].groupby(["lang", "label"]).ngroups
    return (origin.map(EXTRA_WEIGHT).fillna(1) * unit / n).to_numpy()


def with_augmentation(df):
    rng = random.Random(SEED)
    own = df[df.source == "synthetic"]              # both classes, so a trick alone is not a scam sign
    parts = [(own, augment), (own, latin), (own[own.scheme != "otp"].sample(frac=.5, random_state=SEED), add_number)]
    copies = [d.assign(text=[change(t, rng) for t in d.text]) for d, change in parts]
    return pd.concat([df, *copies], ignore_index=True)


def fit(name, df):
    make, aug = MODELS[name]
    if aug:
        df = with_augmentation(df)
    model = make()
    model.fit(df.text, df.label, **{model.steps[-1][0] + "__sample_weight": weights(df)})
    return model


def scores(y, p):
    pred = (np.asarray(p) >= .5).astype(int)
    pr, rc, f1, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
    fp = int(((pred == 1) & (np.asarray(y) == 0)).sum())
    return dict(accuracy=accuracy_score(y, pred), balanced_accuracy=balanced_accuracy_score(y, pred), precision=pr, recall=rc, f1=f1,
                false_alarm_rate=fp / max(int((np.asarray(y) == 0).sum()), 1), n=len(y))


def scheme_model():
    return make_pipeline(char_tfidf(preprocessor=normalize), LogisticRegression(C=10, max_iter=2000, class_weight="balanced"))


def main():
    for folder in ("models", "reports"):       # Git does not keep empty folders
        (ROOT / folder).mkdir(exist_ok=True)
    df = build()
    if not external.available():
        sys.exit("The test messages are missing. Run: python -m src.external")
    ch, telegram = external.independent_test(), external.telegram_test()
    dev = holdout("dev_set.tsv")
    seen = {normalize(t) for t in df.text}
    ch, telegram = (d[[normalize(t) not in seen for t in d.text]].reset_index(drop=True) for d in (ch, telegram))
    extra = df.source.isin(list(EXTRA_WEIGHT))
    cv = StratifiedGroupKFold(5, shuffle=True, random_state=SEED)
    strata = df.lang + df.label.astype(str)
    own = np.flatnonzero(~extra)      # cross-validation scores our own messages; added sets always stay in training
    folds = [(np.r_[own[a], np.flatnonzero(extra)], own[b]) for a, b in cv.split(df.iloc[own], strata.iloc[own], df.group.iloc[own])]
    assert all(set(df.group.iloc[a]).isdisjoint(df.group.iloc[b]) for a, b in folds)

    rep = {"dataset": {f"{s}/{l}/{'scam' if y else 'safe'}": int(n) for (s, l, y), n in df.groupby(["source", "lang", "label"]).size().items()},
           "cv": {}, "test": {}, "telegram": {}, "dev": {}, "attacks": {}}
    rng = random.Random(1)
    attacked = {a: [f(t, rng) for t in ch.text] for a, f in ATTACKS.items()}
    final = {}
    for name in MODELS:
        oof = np.zeros(len(df))
        for tr, te in folds:
            oof[te] = fit(name, df.iloc[tr]).predict_proba(df.text.iloc[te])[:, 1]
        rep["cv"][name] = {l: scores(df.label[~extra & (df.lang == l)], oof[~extra & (df.lang == l)]) for l in ["en", "ru", "kk", "mixed"]}
        m = final[name] = fit(name, df)
        p = m.predict_proba(ch.text)[:, 1]
        rep["test"][name] = {"all": scores(ch.label, p), **{l: scores(ch.label[ch.lang == l], p[ch.lang == l]) for l in ["ru", "kk"]},
                             **{s: scores(ch.label[ch.source == s], p[ch.source == s]) for s in ch.source.unique()}}
        rep["telegram"][name] = scores(telegram.label, m.predict_proba(telegram.text)[:, 1])
        rep["dev"][name] = scores(dev.label, m.predict_proba(dev.text)[:, 1])
        rep["attacks"][name] = {a: scores(ch.label, m.predict_proba(t)[:, 1]) for a, t in attacked.items()}
        print(f"{name:34s} CV F1", {l: round(v["f1"], 3) for l, v in rep["cv"][name].items()},
              "| test", {k: round(v, 3) for k, v in rep["test"][name]["all"].items()},
              "| telegram", {k: round(v, 3) for k, v in rep["telegram"][name].items()},
              "| attack recall/FAR", {a: (round(v["recall"], 2), round(v["false_alarm_rate"], 2)) for a, v in rep["attacks"][name].items()})
        if name == MAIN:
            errors = ch.assign(probability=p.round(3))[(p >= .5) != (ch.label == 1)]
            errors.to_csv(ROOT / "reports/test_errors.csv", index=False)
            cm = confusion_matrix(ch.label, p >= .5)

    sc = df[(df.label == 1) & (df.scheme != "")]
    schemes = scheme_model()
    ok = np.zeros(len(sc), bool)
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(sc, sc.scheme, sc.group):
        ok[te] = scheme_model().fit(sc.text.iloc[tr], sc.scheme.iloc[tr]).predict(sc.text.iloc[te]) == sc.scheme.iloc[te]
    schemes.fit(sc.text, sc.scheme)
    cs = dev[dev.label == 1]
    rep["scheme"] = {"classes": sc.scheme.nunique(), "cv_accuracy": float(ok.mean()), "dev_accuracy": float((schemes.predict(cs.text) == cs.scheme).mean())}
    print("Scheme classifier", rep["scheme"])

    real = real_messages()
    if len(real) >= 10:
        rep["real"] = {}
        for n, m in final.items():
            p = m.predict_proba(real.text)[:, 1]
            rep["real"][n] = {"all": scores(real.label, p), **{l: scores(real.label[real.lang == l], p[real.lang == l]) for l in real.lang.unique()}}
        print("Real messages", rep["real"][MAIN])

    joblib.dump({"risk": final[MAIN], "scheme": schemes}, ROOT / "models/senimcheck.joblib", compress=3)
    (ROOT / "reports/metrics.json").write_text(json.dumps(rep, indent=2))
    plots(rep, cm)


def plots(rep, cm):
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    names, colors = list(MODELS), ["#c9ced6", "#9aa5b4", "#5f7d9c", "#0b7a75"]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    keys = ["no trick"] + list(ATTACKS)
    label = {"no trick": "No trick", "homoglyph": "Look-alike\nletters", "kz_letters": "Kazakh letters\nreplaced", "latin": "Latin\nspelling",
             "spacing": "Spaces inside\nwords", "leet": "Digits for\nletters*", "typos": "Typos*"}
    for i, n in enumerate(names):
        v = [rep["test"][n]["all"]["f1"]] + [rep["attacks"][n][a]["f1"] for a in ATTACKS]
        ax.bar(np.arange(len(keys)) + (i - 1.5) * .2, v, .18, color=colors[i], label=n)
    ax.set_xticks(range(len(keys)), [label[k] for k in keys])
    ax.set(ylim=(0, 1), ylabel="F1-score", title="F1 on the independent test, by evasion trick")
    ax.legend(frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(.5, -.2))
    fig.text(.99, .01, "* not used in training", ha="right", fontsize=9, color="#555")
    fig.savefig(ROOT / "reports/robustness.png", dpi=160, bbox_inches="tight")
    fig, ax = plt.subplots(figsize=(4.2, 3.8))
    ax.imshow(cm, cmap="GnBu")
    for (i, j), v in np.ndenumerate(cm):
        ax.text(j, i, v, ha="center", va="center", fontsize=18, color="white" if v > cm.max() * .6 else "#222")
    ax.set_xticks([0, 1], ["Safe", "Scam"]); ax.set_yticks([0, 1], ["Safe", "Scam"])
    ax.set(xlabel="Predicted", ylabel="Actual", title="SenimCheck, independent test")
    fig.savefig(ROOT / "reports/confusion_matrix.png", dpi=160, bbox_inches="tight")


if __name__ == "__main__":
    main()
