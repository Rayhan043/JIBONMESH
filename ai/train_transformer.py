"""OPTIONAL 5th model: fine-tune a Bangla language model (as described in the proposal).

Run on Google Colab (GPU runtime):
    !pip install transformers torch scikit-learn pandas
    !python ai/train_transformer.py --task category
    !python ai/train_transformer.py --task urgency

NOTE: written to follow the standard Hugging Face API, but NOT executed in the environment that
generated this project (no internet to Hugging Face there). Check it on Colab before relying on it.
It writes metrics to ai/reports/<task>_transformer.json using the SAME test split as train_classical.py,
so the numbers can be put in the same comparison table. The backend does not load this model by default.
"""
import argparse
import json
from pathlib import Path

import pandas as pd
import torch
from sklearn.metrics import accuracy_score, precision_recall_fscore_support
from transformers import AutoModelForSequenceClassification, AutoTokenizer, Trainer, TrainingArguments

from train_classical import ROOT, split_three


class TextDS(torch.utils.data.Dataset):
    def __init__(self, texts, labels, tok):
        self.enc = tok(list(texts), truncation=True, padding=True, max_length=96)
        self.labels = list(labels)

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, i):
        item = {k: torch.tensor(v[i]) for k, v in self.enc.items()}
        item["labels"] = torch.tensor(self.labels[i])
        return item


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", choices=["category", "urgency"], required=True)
    ap.add_argument("--model", default="csebuetnlp/banglabert")
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--data", default=str(ROOT / "ai" / "data" / "messages.csv"))
    a = ap.parse_args()

    df = pd.read_csv(a.data, encoding="utf-8-sig").dropna(subset=["text", "category", "urgency"])
    df["text"] = df["text"].astype(str)
    train, val, test = split_three(df, a.task)
    classes = sorted(df[a.task].unique())
    c2i = {c: i for i, c in enumerate(classes)}

    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForSequenceClassification.from_pretrained(a.model, num_labels=len(classes))
    args = TrainingArguments(output_dir=str(ROOT / "ai" / "transformer_out" / a.task), num_train_epochs=a.epochs,
                             per_device_train_batch_size=16, learning_rate=3e-5, logging_steps=50, save_strategy="no",
                             report_to=[])
    trainer = Trainer(model=model, args=args, train_dataset=TextDS(train["text"], train[a.task].map(c2i), tok))
    trainer.train()

    out = trainer.predict(TextDS(test["text"], test[a.task].map(c2i), tok))
    pred = out.predictions.argmax(axis=1)
    y = test[a.task].map(c2i).values
    p, r, f, _ = precision_recall_fscore_support(y, pred, average="macro", zero_division=0)
    res = {"model": a.model, "task": a.task, "accuracy": float(accuracy_score(y, pred)),
           "precision": float(p), "recall": float(r), "f1": float(f)}
    path = ROOT / "ai" / "reports"
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{a.task}_transformer.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(res)


if __name__ == "__main__":
    main()
