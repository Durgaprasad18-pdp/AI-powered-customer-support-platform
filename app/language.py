import re


_HINDI_SCRIPT = re.compile(r"[\u0900-\u097F]")
_HINDI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_ORDER_REFERENCE = re.compile(r"#?\d{5}")


def detect_language(text: str) -> str:
    return "hi" if _HINDI_SCRIPT.search(text) else "en"


def normalize_digits(text: str) -> str:
    return text.translate(_HINDI_DIGITS)


def turn_language(message: str, previous_question: str = "") -> str:
    if _ORDER_REFERENCE.fullmatch(message.strip()):
        return detect_language(previous_question or message)
    return detect_language(message)
