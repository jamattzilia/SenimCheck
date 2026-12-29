"""Build the model when it is missing, for example on Streamlit Community Cloud.

The trained model is not in Git, because part of the training data has no licence.
This trains only the final model. The full evaluation is in src/train.py.
"""
import joblib

from . import external
from .dataset import build
from .predict import MODEL
from .train import MAIN, fit, scheme_model


def ensure_model():
    if MODEL.exists():
        return
    if not external.available():
        external.download()
    df = build()
    scams = df[(df.label == 1) & (df.scheme != "")]
    bundle = {"risk": fit(MAIN, df), "scheme": scheme_model().fit(scams.text, scams.scheme)}
    MODEL.parent.mkdir(exist_ok=True)
    part = MODEL.with_suffix(".part")      # rename at the end, so a stopped run leaves no broken model
    joblib.dump(bundle, part, compress=3)
    part.replace(MODEL)
