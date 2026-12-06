"""AI module: category + urgency classification, detail extraction, duplicate detection.

If trained models exist in MODEL_DIR (category_model.joblib / urgency_model.joblib, produced by
ai/train_classical.py) they are used. Otherwise a transparent keyword-rule fallback is used so the
system still works end to end. Every prediction is logged with its model version (AI-07).
All output is a SUGGESTION for the human operator (AI-06).
"""
from __future__ import annotations

import json
import math
import re
from difflib import SequenceMatcher
from pathlib import Path

CATEGORIES = ["Medical", "Rescue", "Food", "Water", "Shelter", "Other"]
URGENCIES = ["Critical", "High", "Medium", "Low"]

# ---------------------------------------------------------------- rule-based fallback
_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

# Phrases are removed from the text once counted, so e.g. "খাবার পানি" counts as water, not food.
_RESCUE_PHRASES = ["water is rising", "পানি বাড়"]
_WATER_PHRASES = [
    "খাবার পানি", "পান করার পানি", "বিশুদ্ধ পানি", "পানীয়", "পানির ট্যাবলেট", "টিউবওয়েল",
    "drinking water", "clean water", "safe water", "water tablet", "water purification", "tubewell", "water",
    "khabar pani", "pan korar pani", "bishuddho pani", "pani shodhon", "pani nai",
]
_KEYWORDS: dict[str, list[str]] = {
    "Medical": [
        "অসুস্থ", "ওষুধ", "ডাক্তার", "হাসপাতাল", "আহত", "জ্বর", "ব্যথা", "রক্ত", "গর্ভবতী", "শ্বাস", "চিকিৎসা",
        "medicine", "doctor", "injured", "hospital", "sick", "bleeding", "pregnant", "fever", "ambulance", "breathe",
        "osustho", "oshudh", "ahoto", "rokto", "betha", "chikitsa", "gorbho", "jor ",
    ],
    "Rescue": [
        "উদ্ধার", "আটকে", "আটকা", "নৌকা", "চাপা", "ডুবে যাচ্ছ", "বের করে",
        "rescue", "trapped", "stuck", "stranded", "boat", "drowning", "evacuat", "buried",
        "uddhar", "atke", "atka", "naika", "chapa", "ber kore",
    ],
    "Shelter": [
        "আশ্রয়", "থাকার জায়গা", "তাঁবু", "কম্বল", "ঘর ভেঙে", "ঘর নেই", "বাড়ি ভেসে",
        "shelter", "tent", "homeless", "blanket", "nowhere to stay", "place to sleep", "home collapsed",
        "ashroy", "thakar jayga", "tambu", "kombol", "ghor bhenge", "ghor nai", "bari bheshe",
    ],
    "Food": [
        "খাবার", "চাল", "ডাল", "খিদে", "না খেয়ে", "বিস্কুট", "চিড়া", "রান্না",
        "food", "hungry", "rice", "lentil", "biscuit", "eaten", "cook",
        "khabar", "khide", "na kheye", "shukno", "ranna", "chal ", "dal ",
    ],
}
_PRIORITY = ["Medical", "Rescue", "Water", "Shelter", "Food"]

_URG_LOW = ["সময় পেলে", "তাড়া নেই", "জরুরি নয়", "no rush", "not urgent", "whenever you can", "can wait",
            "somoy pele", "tara nai", "joruri na"]
_URG_CRITICAL = ["এখনই", "জীবন", "মারা যাচ্ছ", "মারা যাবে", "অজ্ঞান", "শ্বাস নিতে পারছ", "খুব জরুরি", "জরুরি",
                 "urgent", "immediately", "dying", "unconscious", "life in danger", "critical", "right now",
                 "not breathing", "ekhoni", "jibon", "mara jache", "joruri"]
_URG_HIGH = ["দ্রুত", "তাড়াতাড়ি", "asap", "as soon as possible", "quickly", "hurry", "soon",
             "jaldi", "joldi", "taratari"]

_WORD_NUMS = {"এক": 1, "দুই": 2, "দু": 2, "তিন": 3, "চার": 4, "পাঁচ": 5, "ছয়": 6, "সাত": 7, "আট": 8, "নয়": 9, "দশ": 10,
              "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(_BN_DIGITS).lower()).strip()


def _strip_phrases(text: str, phrases: list[str]) -> tuple[str, int]:
    count = 0
    for p in sorted(phrases, key=len, reverse=True):
        n = text.count(p)
        if n:
            count += n
            text = text.replace(p, " ")
    return text, count


def rule_category(text: str) -> str:
    t = _normalize(text) + " "
    scores = {c: 0 for c in CATEGORIES}
    t, n = _strip_phrases(t, _RESCUE_PHRASES)
    scores["Rescue"] += n
    t, n = _strip_phrases(t, _WATER_PHRASES)
    scores["Water"] += n
    for cat, words in _KEYWORDS.items():
        scores[cat] += sum(t.count(w) for w in words)
    best = max(_PRIORITY, key=lambda c: (scores[c], -_PRIORITY.index(c)))
    return best if scores[best] > 0 else "Other"


def rule_urgency(text: str, category: str | None = None) -> str:
    t = _normalize(text)
    if any(k in t for k in _URG_LOW):
        return "Low"
    if any(k in t for k in _URG_CRITICAL):
        return "Critical"
    if any(k in t for k in _URG_HIGH):
        return "High"
    return "High" if category in ("Medical", "Rescue") else "Medium"


def extract_people(text: str) -> int | None:
    t = _normalize(text)
    m = re.search(r"(\d{1,4})\s*(?:জন|people|persons?|members?|jon|lok|children|kids|child)", t)
    if m:
        return int(m.group(1))
    m = re.search(r"(?:family of|total|about|around|প্রায়)\s*(\d{1,4})", t)
    if m:
        return int(m.group(1))
    m = re.search(r"(" + "|".join(sorted(_WORD_NUMS, key=len, reverse=True)) + r")\s*(?:জন|people|persons?)", t)
    if m:
        return _WORD_NUMS[m.group(1)]
    return None


def extract_needs(text: str) -> list[str]:
    t = _normalize(text) + " "
    needs: list[str] = []
    t, n_water = _strip_phrases(t, _WATER_PHRASES)
    if any(w in t for w in _KEYWORDS["Medical"]):
        needs.append("medical")
    if any(w in t for w in _KEYWORDS["Food"]):
        needs.append("food")
    if n_water:
        needs.append("water")
    return needs


# ---------------------------------------------------------------- model wrapper
def _confidence(pipe, text: str, label: str) -> float | None:
    try:
        if hasattr(pipe, "predict_proba"):
            proba = pipe.predict_proba([text])[0]
            return round(float(max(proba)), 4)
        if hasattr(pipe, "decision_function"):
            scores = pipe.decision_function([text])[0]
            exps = [math.exp(float(s) - float(max(scores))) for s in scores]
            return round(max(exps) / sum(exps), 4)
    except Exception:
        return None
    return None


class AIService:
    def __init__(self) -> None:
        self.category_model = None
        self.urgency_model = None
        self.version = "rules-v1"

    def load(self, model_dir: str) -> None:
        d = Path(model_dir)
        cat, urg, meta = d / "category_model.joblib", d / "urgency_model.joblib", d / "model_meta.json"
        if not (cat.exists() and urg.exists()):
            return
        try:
            import joblib

            self.category_model = joblib.load(cat)
            self.urgency_model = joblib.load(urg)
            self.version = json.loads(meta.read_text(encoding="utf-8")).get("version", "ml-unknown") if meta.exists() else "ml-unknown"
        except Exception as exc:  # keep running with rules if a model cannot be loaded
            print(f"[ai] could not load models ({exc}); using rule-based fallback")
            self.category_model = self.urgency_model = None
            self.version = "rules-v1"

    @property
    def using_models(self) -> bool:
        return self.category_model is not None and self.urgency_model is not None

    def predict(self, text: str) -> dict:
        if self.using_models:
            category = str(self.category_model.predict([text])[0])
            urgency = str(self.urgency_model.predict([text])[0])
            c_conf = _confidence(self.category_model, text, category)
            u_conf = _confidence(self.urgency_model, text, urgency)
        else:
            category = rule_category(text)
            urgency = rule_urgency(text, category)
            c_conf = u_conf = None
        needs = extract_needs(text)
        return {
            "category": category,
            "urgency": urgency,
            "category_confidence": c_conf,
            "urgency_confidence": u_conf,
            "people_count": extract_people(text),
            "needs": needs,
            "model_version": self.version,
        }


ai_service = AIService()


# ---------------------------------------------------------------- duplicate detection (F4)
def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dlmb = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def text_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, _normalize(a), _normalize(b)).ratio()


def is_likely_duplicate(new_text, new_lat, new_lon, old_text, old_lat, old_lon) -> bool:
    sim = text_similarity(new_text, old_text)
    if None not in (new_lat, new_lon, old_lat, old_lon):
        return haversine_m(new_lat, new_lon, old_lat, old_lon) <= 300 and sim >= 0.6
    return sim >= 0.9
