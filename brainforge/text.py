import re
import unicodedata


def _tokens(text: str) -> set[str]:
    normalized = unicodedata.normalize("NFD", text.casefold())
    plain = "".join(c for c in normalized if not unicodedata.combining(c))
    return set(re.findall(r"[^\W_]+", plain))
