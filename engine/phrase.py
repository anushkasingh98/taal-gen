import unicodedata
from itertools import groupby


def without_punctuation(text: str) -> str:
    """Keep whitespace and separate adjacent bols when punctuation divides them."""
    parts: list[str] = []
    offset = 0
    for punctuation, chars in groupby(text, lambda char: unicodedata.category(char).startswith("P")):
        run = "".join(chars)
        end = offset + len(run)
        if not punctuation:
            parts.append(run)
        elif offset and end < len(text) and not (text[offset - 1].isspace() or text[end].isspace()):
            parts.append(" ")
        offset = end
    return "".join(parts)
