"""Builds a SYNTHETIC starter dataset of emergency messages (Bangla, English, Banglish, mixed).

Usage:  python ai/generate_dataset.py --n 4000 --seed 42
Output: ai/data/messages.csv  (text, category, urgency, lang)

IMPORTANT: this is a starter set made from templates. Scores measured on it are optimistic because
many messages share the same sentence parts. For the final report, extend it with your own hand-written,
hand-labelled messages and describe how it was built (as promised in the proposal).
"""
import argparse
import csv
import random
from pathlib import Path

CORES = {
    "Medical": {
        "bn": ["আমার মা অসুস্থ, ওষুধ দরকার", "একজন আহত হয়েছে, ডাক্তার দরকার", "গর্ভবতী নারীর ব্যথা উঠেছে, হাসপাতালে নিতে হবে",
               "বাচ্চার জ্বর অনেক বেশি, ওষুধ নেই", "বৃদ্ধ মানুষটি শ্বাস নিতে পারছেন না", "রক্ত পড়ছে, চিকিৎসা দরকার"],
        "en": ["my mother is sick and needs medicine", "someone is injured and needs a doctor",
               "a pregnant woman is in labour pain and needs a hospital", "the child has a very high fever and we have no medicine",
               "an old man is struggling to breathe", "there is bleeding and we need medical help"],
        "banglish": ["amar ma osustho, oshudh dorkar", "ekjon ahoto, doctor lagbe", "gorbhoboti nari betha, hospital e nite hobe",
                     "baccha r jor onek beshi, oshudh nai", "buro manush shash nite parche na", "rokto porche, chikitsa dorkar"],
    },
    "Rescue": {
        "bn": ["বন্যার পানিতে আটকে আছি, উদ্ধার করুন", "ছাদে আটকা পড়েছি, নৌকা পাঠান", "ভূমিধসে ঘর ধসে গেছে, মানুষ চাপা পড়েছে",
               "পানি বাড়ছে, আমাদের বের করে নিন", "গাছ পড়ে রাস্তা বন্ধ, আমরা আটকা পড়েছি"],
        "en": ["we are trapped by the flood water, please rescue us", "stuck on the roof, please send a boat",
               "a landslide buried the house and people are trapped", "water is rising and we need to be evacuated",
               "we are stranded and cannot get out of the house"],
        "banglish": ["bonnar panite atke achi, uddhar korun", "chader upor atka porechi, naika pathan",
                     "bhumidhoshe ghor dhoshe geche, manush chapa poreche", "pani barche, amader ber kore nin",
                     "gach pore rasta bondho, amra atka porechi"],
    },
    "Food": {
        "bn": ["খাবার নেই, দুই দিন ধরে না খেয়ে আছি", "শুকনো খাবার দরকার", "বাচ্চাদের জন্য চাল আর ডাল দরকার",
               "রান্নার কিছু নেই, খাবার পাঠান", "খিদেয় কষ্ট পাচ্ছি, বিস্কুট বা চিড়া দরকার"],
        "en": ["we have no food and have not eaten for two days", "we need dry food", "we need rice and lentils for the children",
               "nothing left to cook, please send food", "we are very hungry and need biscuits or flattened rice"],
        "banglish": ["khabar nai, dui din dhore na kheye achi", "shukno khabar dorkar", "baccha der jonno chal ar dal dorkar",
                     "ranna korar kichu nai, khabar pathan", "khide te kosto pachchi, biscuit lagbe"],
    },
    "Water": {
        "bn": ["খাবার পানি নেই, টিউবওয়েল ডুবে গেছে", "বিশুদ্ধ পানি দরকার", "পানির ট্যাবলেট দরকার",
               "পান করার পানি শেষ হয়ে গেছে", "পানীয় জল পাচ্ছি না"],
        "en": ["no drinking water, the tubewell is submerged", "we need clean drinking water", "we need water purification tablets",
               "our drinking water has run out", "we cannot find safe water to drink"],
        "banglish": ["khabar pani nai, tubewell dube geche", "bishuddho pani dorkar", "pani shodhoner tablet lagbe",
                     "pan korar pani shesh hoye geche", "pan korar moto pani pachchi na"],
    },
    "Shelter": {
        "bn": ["বাড়ি ভেসে গেছে, থাকার জায়গা নেই", "আশ্রয় কেন্দ্রে জায়গা দরকার", "ঘর ভেঙে গেছে, রাতে থাকার জায়গা নেই",
               "তাঁবু বা কম্বল দরকার", "আমাদের আশ্রয় দরকার, ঘর নেই"],
        "en": ["our house was washed away and we have nowhere to stay", "we need a place in a shelter centre",
               "our home collapsed and we have no place to sleep tonight", "we need a tent or blankets", "we are homeless and need shelter"],
        "banglish": ["bari bheshe geche, thakar jayga nai", "ashroy kendro te jayga dorkar", "ghor bhenge geche, raate thakar jayga nai",
                     "tambu ba kombol lagbe", "amader ashroy dorkar, ghor nai"],
    },
    "Other": {
        "bn": ["রাস্তা বন্ধ হয়ে গেছে, খবর জানতে চাই", "মোবাইল চার্জ দেওয়ার জায়গা দরকার", "আত্মীয়ের কোনো খোঁজ পাচ্ছি না",
               "বর্তমান পরিস্থিতি জানতে চাই", "বিদ্যুৎ নেই, খবর পাঠাতে চাই"],
        "en": ["the road is blocked and we want information", "we need a place to charge our phones", "we cannot find our relatives",
               "we want to know the current situation", "there is no electricity and we want to pass a message"],
        "banglish": ["rasta bondho hoye geche, khobor jante chai", "mobile charge deyar jayga dorkar", "attiyoyer kono khoj pachchi na",
                     "bortoman poristhiti jante chai", "biddut nai, khobor pathate chai"],
    },
}

URGENCY_PHRASES = {
    "Critical": {
        "bn": ["এখনই সাহায্য দরকার, জীবন বিপন্ন", "দ্রুত আসুন, মারা যাচ্ছে", "এখনই আসুন, অবস্থা খুবই খারাপ"],
        "en": ["urgent, life in danger", "please come immediately, it is critical", "right now, he is unconscious"],
        "banglish": ["ekhoni lagbe, jibon jhukite", "jaldi ashen, mara jache", "khub joruri, ekhoni ashen"],
    },
    "High": {
        "bn": ["দ্রুত সাহায্য পাঠান", "তাড়াতাড়ি আসুন", "যত দ্রুত সম্ভব"],
        "en": ["please send help as soon as possible", "need help quickly", "please hurry"],
        "banglish": ["taratari help pathan", "joldi ashen", "jototo taratari shombhob"],
    },
    "Medium": {
        "bn": ["আজ রাতের মধ্যে সাহায্য পেলে ভালো হয়", "আগামীকাল সকালের মধ্যে দরকার", "সাহায্য দরকার"],
        "en": ["need help by tonight", "help needed sometime today", "we need help by tomorrow morning"],
        "banglish": ["aaj raat er moddhe lagbe", "kal shokaler moddhe dorkar", "sahajjo dorkar"],
    },
    "Low": {
        "bn": ["সময় পেলে সাহায্য করবেন", "তাড়া নেই, সুবিধামতো আসবেন", "জরুরি নয়, পরে হলেও চলবে"],
        "en": ["no rush, whenever you can", "not urgent, help when possible", "can wait a few days"],
        "banglish": ["somoy pele sahajjo korben", "tara nai, shubidhamoto ashen", "joruri na, pore holeo cholbe"],
    },
}

# Realistic skew: medical/rescue are more often critical, "other" is mostly low.
URGENCY_WEIGHTS = {
    "Medical": [0.45, 0.35, 0.15, 0.05], "Rescue": [0.40, 0.35, 0.20, 0.05], "Food": [0.10, 0.30, 0.40, 0.20],
    "Water": [0.15, 0.35, 0.35, 0.15], "Shelter": [0.05, 0.25, 0.40, 0.30], "Other": [0.02, 0.08, 0.35, 0.55],
}
URGENCY_ORDER = ["Critical", "High", "Medium", "Low"]
PEOPLE = {"bn": "আমরা {n} জন আছি", "en": "{n} people here", "banglish": "amra {n} jon achi"}
BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
LANG_WEIGHTS = {"bn": 0.30, "en": 0.25, "banglish": 0.25, "mixed": 0.20}


def typo(text: str, rng: random.Random) -> str:
    words = text.split(" ")
    i = rng.randrange(len(words))
    w = words[i]
    if len(w) > 3 and w.isascii():
        j = rng.randrange(1, len(w) - 1)
        w = w[:j] + w[j + 1:] if rng.random() < 0.5 else w[:j] + w[j + 1] + w[j] + w[j + 2:]
        words[i] = w
    return " ".join(words)


def make_message(rng: random.Random):
    cat = rng.choices(list(CORES), weights=[1, 1, 1, 1, 1, 1])[0]
    urg = rng.choices(URGENCY_ORDER, weights=URGENCY_WEIGHTS[cat])[0]
    lang = rng.choices(list(LANG_WEIGHTS), weights=list(LANG_WEIGHTS.values()))[0]
    if lang == "mixed":
        core_lang, urg_lang = rng.choice([("bn", "en"), ("en", "bn"), ("banglish", "en"), ("en", "banglish")])
        people_lang = rng.choice(["bn", "en", "banglish"])
    else:
        core_lang = urg_lang = people_lang = lang
    parts = [rng.choice(CORES[cat][core_lang])]
    if rng.random() < 0.6:
        n = rng.randint(1, 12)
        p = PEOPLE[people_lang].format(n=n)
        if people_lang == "bn" and rng.random() < 0.3:
            p = p.translate(BN_DIGITS)
        parts.append(p)
    parts.append(rng.choice(URGENCY_PHRASES[urg][urg_lang]))
    if rng.random() < 0.3:
        rng.shuffle(parts)
    text = ", ".join(parts)
    if lang in ("en", "banglish", "mixed") and rng.random() < 0.25:
        text = typo(text, rng)
    if rng.random() < 0.10 and text.isascii():
        text = text.upper()
    if urg == "Critical" and rng.random() < 0.15:
        text += "!!!"
    return text, cat, urg, lang


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(Path(__file__).parent / "data" / "messages.csv"))
    a = ap.parse_args()
    rng = random.Random(a.seed)
    seen, rows, tries = set(), [], 0
    while len(rows) < a.n and tries < a.n * 30:
        tries += 1
        text, cat, urg, lang = make_message(rng)
        if text in seen:
            continue
        seen.add(text)
        rows.append((text, cat, urg, lang))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig so Excel shows Bangla correctly
        w = csv.writer(f)
        w.writerow(["text", "category", "urgency", "lang"])
        w.writerows(rows)
    print(f"Wrote {len(rows)} unique messages to {out}")


if __name__ == "__main__":
    main()
