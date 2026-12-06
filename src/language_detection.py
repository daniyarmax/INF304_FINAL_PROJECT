"""Rule-based Kazakh / Russian language classification of video text.

Why rule-based?
  General language-ID libraries are weak on short Kazakh texts and often
  confuse Kazakh Cyrillic with Russian. Kazakh, however, has letters that do
  not exist in Russian, which gives a transparent, explainable signal.

Signals (title is weighted more than description, because descriptions often
contain boilerplate such as links or channel promotion in another language):
  1. Kazakh-specific Cyrillic letters: ә ғ қ ң ө ұ ү һ і
  2. Kazakh Latin-script letters (2021 alphabet): á ǵ ń ó ú ý ı ş ç ğ
  3. Kazakh and Russian function words (stopwords).
  4. Uploader-declared metadata (defaultAudioLanguage / defaultLanguage) is a
     weak tie-breaker only; it is often missing or wrong.

The channel name or location is NEVER used.

Output labels: 'kazakh', 'russian', 'mixed', 'other' (Latin text that is not
Kazakh, e.g. English) and 'unknown' (too little text). Each comes with a
confidence in [0, 1] and the method string.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

KZ_CYR = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")
KZ_LAT = set("áǵńóúýışçğÁǴŃÓÚÝŞÇĞ")
CYRILLIC = re.compile(r"[а-яёәғқңөұүһі]", re.IGNORECASE)
LATIN = re.compile(r"[a-z]", re.IGNORECASE)
WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
URL = re.compile(r"https?://\S+|www\.\S+")
HASHTAG_MENTION = re.compile(r"[#@]\S+")

KZ_STOP = {
    "және", "мен", "бен", "пен", "бұл", "осы", "сол", "деп", "үшін", "туралы", "қалай", "неге",
    "жылы", "бар", "жоқ", "емес", "ғой", "екен", "болды", "болады", "керек", "біз", "сіз",
    "олар", "оның", "мұнда", "қазір", "жаңа", "бір", "барлық", "кім", "не", "қай", "дейін",
    "кейін", "соң", "арқылы", "сияқты", "тағы", "әлі", "енді", "бүгін", "ертең", "күні",
    "жыл", "елде", "елі", "сен", "ол", "ма", "ме", "ба", "бе",
    "па", "пе", "шығарылым", "бөлім", "қазақ", "қазақша", "әні", "ән", "тікелей", "эфир",
}
RU_STOP = {
    "и", "в", "во", "не", "на", "что", "как", "это", "для", "по", "с", "со", "о", "об", "из",
    "за", "от", "до", "все", "мы", "вы", "он", "она", "они", "будет", "был", "была", "были",
    "его", "её", "ее", "их", "так", "уже", "или", "но", "а", "к", "у", "же", "ли", "бы",
    "когда", "где", "почему", "кто", "который", "которые", "есть", "нет", "только", "еще",
    "ещё", "очень", "можно", "нужно", "после", "при", "про", "чем", "чтобы", "этот", "эта",
    "сегодня", "новости", "выпуск", "серия", "казахстан", "казахстане", "прямой", "эфир",
    "году", "года", "лет",
}
EN_STOP = {"the", "and", "of", "to", "in", "is", "for", "on", "with", "official", "video",
           "music", "live", "feat", "ft", "my", "you", "how", "what", "new"}

# Words written identically in both languages are excluded from scoring.
_SHARED = KZ_STOP & RU_STOP
KZ_STOP -= _SHARED
RU_STOP -= _SHARED


@dataclass(frozen=True)
class LanguageResult:
    language: str
    confidence: float
    method: str
    kz_score: float
    ru_score: float


def _strip(text: str) -> str:
    text = URL.sub(" ", text or "")
    return HASHTAG_MENTION.sub(" ", text)


def _scores(text: str) -> dict:
    """Return evidence counts for one text field."""
    words = [w.lower() for w in WORD.findall(_strip(text))]
    cyr_words = [w for w in words if CYRILLIC.search(w)]
    lat_words = [w for w in words if LATIN.search(w) or any(c in KZ_LAT for c in w)]
    kz_letter_words = sum(1 for w in cyr_words if any(c in KZ_CYR for c in w))
    kz_latin_words = sum(1 for w in lat_words if any(c in KZ_LAT for c in w))
    kz_stop = sum(1 for w in words if w in KZ_STOP)
    ru_stop = sum(1 for w in words if w in RU_STOP)
    en_stop = sum(1 for w in lat_words if w in EN_STOP)
    return {"n_words": len(words), "n_cyr": len(cyr_words), "n_lat": len(lat_words),
            "kz_letter_words": kz_letter_words, "kz_latin_words": kz_latin_words,
            "kz_stop": kz_stop, "ru_stop": ru_stop, "en_stop": en_stop}


def _field_evidence(s: dict) -> tuple[float, float]:
    """Kazakh vs Russian evidence for one field.

    A Cyrillic word with a Kazakh-only letter is strong Kazakh evidence.
    Cyrillic words WITHOUT Kazakh letters are weak Russian evidence, because
    many Kazakh words also lack special letters (e.g. 'бар', 'жыл').
    """
    kz = 2.0 * s["kz_letter_words"] + 2.0 * s["kz_latin_words"] + 1.5 * s["kz_stop"]
    plain_cyr = s["n_cyr"] - s["kz_letter_words"]
    ru = 0.5 * plain_cyr + 1.5 * s["ru_stop"]
    return kz, ru


def classify(title: str, description: str = "", default_audio_language: str | None = None,
             default_language: str | None = None) -> LanguageResult:
    t, d = _scores(title), _scores((description or "")[:1000])
    t_kz, t_ru = _field_evidence(t)
    d_kz, d_ru = _field_evidence(d)
    kz = 2.0 * t_kz + d_kz          # title weighted double
    ru = 2.0 * t_ru + d_ru

    declared = (default_audio_language or default_language or "").lower()[:2]
    if declared == "kk":
        kz += 1.0
    elif declared == "ru":
        ru += 1.0

    total = kz + ru
    n_cyr = t["n_cyr"] + d["n_cyr"]
    n_lat = t["n_lat"] + d["n_lat"]
    method = "rules:kz_letters+stopwords+declared_metadata"

    if n_cyr == 0:
        if t["kz_latin_words"] + d["kz_latin_words"] >= 2:
            return LanguageResult("kazakh", 0.6, method + ":latin_kz", kz, ru)
        if n_lat >= 3:
            return LanguageResult("other", 0.6, method + ":latin_only", kz, ru)
        return LanguageResult("unknown", 0.0, method + ":no_text", kz, ru)
    if total < 2.0:
        return LanguageResult("unknown", 0.0, method + ":too_little_text", kz, ru)

    kz_share = kz / total
    # The title decides when it is clear; descriptions alone can be boilerplate.
    title_total = t_kz + t_ru
    title_share = t_kz / title_total if title_total else None

    if kz_share >= 0.65:
        label = "kazakh"
    elif kz_share <= 0.30:
        label = "russian"
    else:
        label = "mixed"
    if label == "mixed" and title_share is not None and title_total >= 3:
        if title_share >= 0.75:
            label = "kazakh"
        elif title_share <= 0.20:
            label = "russian"
    confidence = round(max(kz_share, 1 - kz_share) if label != "mixed"
                       else 1 - abs(kz_share - 0.5) * 2, 3)
    # little evidence -> lower confidence
    confidence = round(confidence * min(1.0, total / 8.0), 3)
    return LanguageResult(label, confidence, method, round(kz, 2), round(ru, 2))


def classify_frame(df, title_col="title", desc_col="description",
                   audio_col="default_audio_language", lang_col="default_language"):
    """Vectorised helper: returns a DataFrame with language, confidence, method."""
    import pandas as pd

    results = [classify(r.get(title_col, ""), r.get(desc_col, ""), r.get(audio_col),
                        r.get(lang_col)) for r in df.to_dict("records")]
    return pd.DataFrame([{"language": r.language, "language_confidence": r.confidence,
                          "language_method": r.method, "kz_score": r.kz_score,
                          "ru_score": r.ru_score} for r in results], index=df.index)
