import json
import math
import re
from collections import Counter
from pathlib import Path

import chromadb

from app.language import detect_language


_STOP = set(
    "a an after and are can do does for had have how i if in is it me my of on or the they to was "
    "we what when where which will with you your क्या है हैं मैं मुझे मेरे मेरा मेरी का की के को ने "
    "में से और यह वह था थी सकता सकती सकते सकते हूँ हूं लिए किसी अभी".split()
)
_NORMALIZE = {"returns": "return", "refunds": "refund", "days": "day",
              "shipping": "ship", "shipped": "ship", "delivered": "delivery",
              "returning": "return", "refunded": "refund",
              "लौटा": "वापस", "लौटाना": "वापस", "दिनों": "दिन", "रिटर्न": "वापसी",
              "पैसा": "पैसे", "पांच": "पाँच", "कार्यदिवसों": "कार्यदिवस"}
_WORD = re.compile(r"[a-z]+|[\u0900-\u0963\u0970-\u097F]+")
_UNSUPPORTED = re.compile(
    r"\b(gift[ -]?cards?|international|warrant(?:y|ies)|loyalty|coupons?|cash on delivery)\b"
    r"|गि(?:फ़?|फ़)्ट\s*कार्ड|उपहार\s*कार्ड|अंतरराष्ट्रीय|अंतर्राष्ट्रीय|वारंटी|कूपन|कैश\s*ऑन\s*डिलीवरी",
    re.I,
)


def terms(text: str):
    return [_NORMALIZE.get(token, token) for token in _WORD.findall(text.lower())
            if token not in _STOP]


def has_unsupported_topic(question: str):
    return bool(_UNSUPPORTED.search(question))


class PolicyIndex:
    def __init__(self):
        path = Path(__file__).resolve().parents[1] / "data" / "store-policies.json"
        sections = json.loads(path.read_text(encoding="utf-8"))
        self.client = chromadb.EphemeralClient()
        self.catalogs = {}
        for language, source in (("en", "Store policies"), ("hi", "स्टोर की नीतियाँ")):
            localized = [section if language == "en" else section[language] for section in sections]
            tokens = [Counter(terms(item["keywords"] + " " + item["text"])) for item in localized]
            weights = {
                token: 1 + math.log((1 + len(localized)) / (1 + frequency))
                for token, frequency in Counter(token for doc in tokens for token in doc).items()
            }
            collection = self.client.get_or_create_collection(f"store_policies_{language}", embedding_function=None)
            collection.upsert(
                ids=[section["id"] for section in sections],
                documents=[item["text"] for item in localized],
                metadatas=[{"section": item["section"], "source": source} for item in localized],
                embeddings=[self.embed(doc, weights) for doc in tokens],
            )
            self.catalogs[language] = (collection, weights)

    @staticmethod
    def embed(counts, weights):
        vector = [(1 + math.log(counts[token])) * weight if counts[token] else 0.0
                  for token, weight in weights.items()]
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def search(self, question: str, language: str | None = None):
        collection, weights = self.catalogs[language or detect_language(question)]
        query = self.embed(Counter(terms(question)), weights)
        if not any(query) or has_unsupported_topic(question):
            return []
        result = collection.query(query_embeddings=[query], n_results=3)
        return [
            {"id": id_, "text": document, **metadata}
            for id_, document, metadata, distance in zip(
                result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0],
                strict=True,
            )
            if distance <= 1.66
        ]
