"""Ticket category prediction: TF-IDF features + Logistic Regression."""

import csv
import json
import threading
from datetime import datetime

import joblib
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import make_pipeline, make_union

from app.config import BACKEND_DIR, get_settings

DATA_FILE = BACKEND_DIR / "data" / "training_tickets.csv"
# Common words that say nothing about the category.
STOP_WORDS = "a an and are as at be by for from i in is it my of on or our that the this to was we when while with".split()
_lock = threading.Lock()
_model = None
_metrics: dict = {}


def _vectorizer():
    """Words catch meaning ("paper jam"). Letter groups catch variations (print, printer, printing)."""
    return make_union(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words=STOP_WORDS),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True),
    )


def train(extra_rows: list[tuple[str, str]] | None = None) -> dict:
    """Train on the CSV plus tickets whose category a human confirmed."""
    global _model, _metrics
    with DATA_FILE.open(encoding="utf-8") as file:
        rows = [(row["text"], row["category"]) for row in csv.DictReader(file)]
    # Repeated texts could land in both the training and the test fold and inflate the score.
    known = {text.lower() for text, _ in rows}
    extra = {text.lower(): (text, label) for text, label in extra_rows or [] if text.lower() not in known}
    rows += extra.values()
    texts, labels = zip(*rows, strict=True)

    candidates = {
        "Logistic Regression": make_pipeline(_vectorizer(), LogisticRegression(alpha=0.1, max_iter=1000)),
        "Naive Bayes": make_pipeline(_vectorizer(), MultinomialNB(alpha=0.3)),
        "Always the most common category": DummyClassifier(strategy="most_frequent"),
    }
    # 5-fold cross-validation: every ticket is scored by a model that never saw it.
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    comparison, details = [], {}
    for name, candidate in candidates.items():
        predicted = cross_val_predict(candidate, texts, labels, cv=folds)
        report = classification_report(labels, predicted, output_dict=True, zero_division=0)
        comparison.append(
            {"model": name, "accuracy": round(report["accuracy"], 4), "macro_f1": round(report["macro avg"]["f1-score"], 4)}
        )
        if name == "Logistic Regression":
            classes = sorted(set(labels))
            details = {
                "classes": classes,
                "confusion_matrix": confusion_matrix(labels, predicted, labels=classes).tolist(),
                "f1_by_category": {c: round(report[c]["f1-score"], 4) for c in classes},
            }

    model = candidates["Logistic Regression"].fit(texts, labels)
    metrics = {
        "version": f"tfidf-logreg-{datetime.now():%Y%m%d%H%M%S}",
        "training_rows": len(rows),
        "confirmed_ticket_rows": len(extra),
        "comparison": comparison,
        **details,
    }
    folder = get_settings().storage_dir
    folder.mkdir(parents=True, exist_ok=True)
    with _lock:
        joblib.dump(model, folder / "classifier.joblib")
        (folder / "classifier_metrics.json").write_text(json.dumps(metrics, indent=2))
        _model, _metrics = model, metrics
    return metrics


def _load() -> None:
    global _model, _metrics
    if _model is not None:
        return
    folder = get_settings().storage_dir
    try:
        _model = joblib.load(folder / "classifier.joblib")
        _metrics = json.loads((folder / "classifier_metrics.json").read_text())
    except FileNotFoundError:
        train()


def get_metrics() -> dict:
    _load()
    return _metrics


def predict(text: str) -> tuple[str, float]:
    """Return the most likely category and its probability."""
    _load()
    probabilities = _model.predict_proba([text])[0]
    best = probabilities.argmax()
    return str(_model.classes_[best]), float(probabilities[best])


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
