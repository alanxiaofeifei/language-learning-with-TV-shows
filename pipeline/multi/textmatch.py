"""Phrase <-> source-line matching for extract_phrases_multi.py (pure functions, no I/O)."""
import re
import unicodedata
from vi_text import fold as _vi_fold, contains_words as _vi_contains

_ZH_DROP = re.compile(r"[\s，。！？、,.!?…\"'“”‘’「」『』《》〈〉—–：；（）()【】\[\]]")
# Hong Kong / Taiwan variant pairs a model may write either way (裡/裏 ...); folded only for matching, never for display.
_YUE_FOLD = str.maketrans({"裏": "裡", "著": "着", "麵": "麪", "綫": "線", "峯": "峰", "啓": "啟", "衞": "衛"})
_ZH_FOLD = str.maketrans({"裏": "裡", "臺": "台", "著": "着", "綫": "線", "啓": "啟", "衞": "衛", "峯": "峰"})

def norm(s, zh, language=None):
    """ja: normalize width and drop spaces, punctuation and symbols. yue: the same plus HK variant folding.
    zh: drop spaces and punctuation. vi: vi_text.fold (casefold, punctuation -> space, diacritics KEPT, old/new tone
    placement folded). es: casefold, strip accents except ñ, every other non [a-z0-9ñ]
    char becomes a space. Other: lowercase, curly -> straight apostrophe,
    every other non [a-z0-9'] char becomes a space, runs of spaces collapse to one."""
    s = s or ""
    if language == "vi":
        return _vi_fold(s)
    if language == "yue":
        # Traditional (HK) Cantonese: like ja, width-normalised with spaces/punctuation/symbols dropped, plus the
        # 裡/裏-style variant folding, and Latin letters case-folded (啲 is sometimes written "D").
        s = unicodedata.normalize("NFKC", s).translate(_YUE_FOLD).casefold()
        return "".join(ch for ch in s if not ch.isspace() and not unicodedata.category(ch).startswith(("P", "S")))
    if language == "ja":
        return "".join(ch for ch in unicodedata.normalize("NFKC", s)
                       if not ch.isspace() and not unicodedata.category(ch).startswith(("P", "S")))
    if language == "fr":
        folded = unicodedata.normalize("NFKD", s.casefold())
        s = "".join(ch for ch in folded if not unicodedata.category(ch).startswith("M")).replace("œ", "oe").replace("æ", "ae")
    if language == "es":
        # Case/accent/punctuation-lenient (¿¡«» drop out), but ñ stays a letter of its own: "año" != "ano".
        folded = unicodedata.normalize("NFD", s.casefold())
        folded = folded.replace("n\u0303", "\u00f1")
        s = "".join(ch for ch in folded if not unicodedata.category(ch).startswith("M"))
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9ñ ]", " ", s)).strip()
    if zh: return _ZH_DROP.sub("", s).translate(_ZH_FOLD)
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'")
    if language == "fr":
        s = s.replace("'", " ")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", s)).strip()

def matches(key, line_norm, zh, language=None):
    """key and line_norm are norm() outputs. zh: substring. vi: whole syllables (any letter, incl. đ ư ơ ă, is a
    word character). Other: whole words only ("go" must not match inside "ago" or "go's")."""
    if not key or not line_norm: return False
    if zh: return key in line_norm
    if language == "vi": return _vi_contains(key, line_norm)
    return re.search(r"(?<![a-z0-9ñ'])" + re.escape(key) + r"(?![a-z0-9ñ'])", line_norm) is not None
