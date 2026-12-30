"""
The accents Tayari can speak in.

Each is named after the place a listener would say it comes from. How each was
tested is in docs/voices.md, and where our own recordings come from is in
voices/README.md.
"""

from typing import NamedTuple, Optional


class Accent(NamedTuple):
    language: str
    voice: str  # one of Pokka's own, or a file in voices/
    variety: Optional[str] = None  # which of a language's varieties Pokka should use


ACCENTS = {
    "ar-001": Accent("ar", "ar", "ar-MSA"),  # Modern Standard, as on the news
    "bn-BD": Accent("bn", "bn-BD.npy"),
    "bn-IN": Accent("bn", "bn"),
    "en-AU": Accent("en", "en-au-m", "en-AU"),
    "en-GB": Accent("en", "en-gb-f", "en-GB"),
    "en-IN": Accent("en", "en-IN.npy", "en-GB"),
    "en-NG": Accent("en", "en-NG.npy", "en-GB"),
    "en-US": Accent("en", "en-us-f", "en-US"),
    "en-ZA": Accent("en", "en-ZA.npy", "en-GB"),
    "es-419": Accent("es", "es"),  # Latin America
    "es-AR": Accent("es", "es-AR.npy"),
    "es-CL": Accent("es", "es-CL.npy"),
    "es-CO": Accent("es", "es-CO.npy"),
    "es-PE": Accent("es", "es-PE.npy"),
    "es-PR": Accent("es", "es-PR.npy"),
    "es-VE": Accent("es", "es-VE.npy"),
    "fa-IR": Accent("fa", "fa"),
    "fr-FR": Accent("fr", "fr"),
    "hi-IN": Accent("hi", "hi"),
    "id-ID": Accent("id", "id"),
    "ja-JP": Accent("ja", "ja-f"),
    "pt-BR": Accent("pt", "pt", "pt-BR"),
    "th-TH": Accent("th", "th"),
    "tr-TR": Accent("tr", "tr"),
    "ur-PK": Accent("ur", "ur"),
    "vi-VN": Accent("vi", "vi"),
    "zh-CN": Accent("zh", "zh"),
}
