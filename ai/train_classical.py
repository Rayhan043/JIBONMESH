"""Train and compare 4 classical algorithms for category and urgency classification.

Usage (from the project root, with the backend venv active):
    python ai/generate_dataset.py
    python ai/train_classical.py

Models compared (all use TF-IDF character n-grams, which handle Bangla, English and spelling variants):
  1. Logistic Regression  (the simple baseline)
  2. Linear SVM
  3. Random Forest
  4. Multinomial Naive Bayes
A 5th model, a fine-tuned Bangla transformer, is in ai/train_transformer.py (optional, run on Colab).

Split: 70% train / 15% validation / 15% test (stratified). The best model is chosen on VALIDATION
macro-F1 and then reported once on the held-out TEST set: Accuracy, Precision, Recall, F1 (macro).
"""
import argparse
import json
import time
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parent.parent
SEED = 42


def split_three(df: pd.DataFrame, label: str):
    train, rest = train_test_split(df, test_size=0.30, stratify=df[label], random_state=SEED)
    val, test = train_test_split(rest, test_size=0.50, stratify=rest[label], random_state=SEED)
    return train, val, test


def make_models() -> dict:
    def vec():
        return TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, max_features=30000)

    return {
        "LogisticRegression (baseline)": Pipeline([("tfidf", vec()), ("clf", LogisticRegression(max_iter=1000, C=5.0))]),
        "LinearSVM": Pipeline([("tfidf", vec()), ("clf", LinearSVC(C=1.0))]),
        "RandomForest": Pipeline([("tfidf", vec()), ("clf", RandomForestClassifier(n_estimators=150, n_jobs=-1, random_state=SEED))]),
        "NaiveBayes": Pipeline([("tfidf", vec()), ("clf", MultinomialNB(alpha=0.1))]),
    }


def scores(y_true, y_pred) -> dict:
    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    return {"accuracy": accuracy_score(y_true, y_pred), "precision": p, "recall": r, "f1": f}


def run_task(df: pd.DataFrame, label: str, out_models: Path, reports: Path) -> dict:
    train, val, test = split_three(df, label)
    print(f"\n=== Task: {label}  (train {len(train)}, val {len(val)}, test {len(test)}) ===")
    rows, fitted = [], {}
    for name, pipe in make_models().items():
        t0 = time.time()
        pipe.fit(train["text"], train[label])
        secs = time.time() - t0
        v = scores(val[label], pipe.predict(val["text"]))
        t = scores(test[label], pipe.predict(test["text"]))
        rows.append({"model": name, "val_f1": v["f1"], "test_accuracy": t["accuracy"], "test_precision": t["precision"],
                     "test_recall": t["recall"], "test_f1": t["f1"], "train_seconds": round(secs, 1)})
        fitted[name] = pipe
        print(f"  {name:32s} val F1 {v['f1']:.3f} | test acc {t['accuracy']:.3f} P {t['precision']:.3f} R {t['recall']:.3f} F1 {t['f1']:.3f}")
    comp = pd.DataFrame(rows).round(4)
    best_name = comp.sort_values("val_f1", ascending=False).iloc[0]["model"]
    best = fitted[best_name]
    print(f"  -> best on validation: {best_name}")
    comp.to_csv(reports / f"{label}_comparison.csv", index=False)

    pred = best.predict(test["text"])
    per_class = pd.DataFrame(classification_report(test[label], pred, output_dict=True, zero_division=0)).T.round(4)
    per_class.to_csv(reports / f"{label}_best_per_class.csv")
    lang_rows = []
    for lang, g in test.assign(pred=pred).groupby("lang"):
        s = scores(g[label], g["pred"])
        lang_rows.append({"lang": lang, "n": len(g), **{k: round(v, 4) for k, v in s.items()}})
    pd.DataFrame(lang_rows).to_csv(reports / f"{label}_best_per_language.csv", index=False)

    joblib.dump(best, out_models / f"{label}_model.joblib")
    return {"best_model": best_name, "test": {k: round(v, 4) for k, v in scores(test[label], pred).items()}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "ai" / "data" / "messages.csv"))
    ap.add_argument("--models-out", default=str(ROOT / "backend" / "models"))
    a = ap.parse_args()

    df = pd.read_csv(a.data, encoding="utf-8-sig").dropna(subset=["text", "category", "urgency"])
    df["text"] = df["text"].astype(str)
    out_models, reports = Path(a.models_out), ROOT / "ai" / "reports"
    out_models.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)

    result = {"category": run_task(df, "category", out_models, reports), "urgency": run_task(df, "urgency", out_models, reports)}
    version = "sklearn-" + time.strftime("%Y%m%d-%H%M%S")
    meta = {"version": version, "category_model": result["category"]["best_model"], "urgency_model": result["urgency"]["best_model"],
            "dataset_rows": int(len(df)), "results": result}
    (out_models / "model_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    (reports / "metrics.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved models to {out_models} (version {version}). Reports in {reports}")
    print("Reminder: scores on the synthetic starter dataset are optimistic. Extend the dataset before reporting final numbers.")


if __name__ == "__main__":
    main()
