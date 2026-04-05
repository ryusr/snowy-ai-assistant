import os
import random
import re
import unicodedata
from html import unescape
from html.parser import HTMLParser
from typing import Any, Dict, List
from urllib.parse import parse_qs, urljoin, urlparse

import requests

from .utils import Spinner

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
SEARCH_LLM_MODEL = os.getenv("SEARCH_LLM_MODEL", "openai/gpt-oss-120b")
SEARCH_RESULT_LIMIT = int(os.getenv("SEARCH_RESULT_LIMIT", "5"))
SEARCH_QUERY_TIMEOUT = int(os.getenv("SEARCH_QUERY_TIMEOUT", "12"))
SEARCH_PROVIDER_TIMEOUT = int(os.getenv("SEARCH_PROVIDER_TIMEOUT", "8"))
SEARCH_SUMMARY_TIMEOUT = int(os.getenv("SEARCH_SUMMARY_TIMEOUT", "18"))
WIKIMEDIA_USER_AGENT = os.getenv(
    "WIKIMEDIA_USER_AGENT",
    "SnowyAI/1.0 (https://localhost; contact: local-dev)",
)
SEARXNG_BASE_URLS = [
    value.strip().rstrip("/")
    for value in os.getenv("SEARXNG_BASE_URL", "").split(",")
    if value.strip()
]
SEARXNG_BASE_URL = SEARXNG_BASE_URLS[0] if SEARXNG_BASE_URLS else ""

SEARCH_KEYWORDS = [
    "เกี่ยวกับ",
    "ค้นหา",
    "ค้นข้อมูล",
    "หาข้อมูล",
    "หาให้หน่อย",
    "หาหน่อย",
    "ช่วยหา",
    "ช่วยค้น",
    "ค้นจากเว็บ",
    "หาบนเว็บ",
    "search",
    "search for",
    "search it",
    "find info",
    "look up",
    "lookup",
    "google",
    "wiki",
    "wikipedia",
    "หาในเว็บ",
    "ค้นในเว็บ",
]

TIMELY_SEARCH_TOPICS = [
    "ล่าสุด",
    "วันนี้",
    "ตอนนี้",
    "ข่าว",
    "ราคา",
    "รีวิว",
    "เปรียบเทียบ",
    "เทียบ",
    "รุ่นไหนดี",
    "อัปเดต",
    "update",
    "news",
    "price",
    "compare",
    "review",
    "release",
    "launch",
]

WEB_SEARCH_TOPICS = [
    "ร้าน",
    "ร้านอาหาร",
    "ร้านข้าว",
    "ร้านข้าวแกง",
    "อร่อย",
    "คาเฟ่",
    "ที่เที่ยว",
    "สถานที่",
    "โรงแรม",
    "ที่พัก",
    "ใกล้ฉัน",
    "ใกล้ๆ",
    "ใกล้",
    "แถว",
    "ย่าน",
    "เขต",
    "จังหวัด",
    "กรุงเทพ",
    "พิกัด",
    "แผนที่",
    "เปิดกี่โมง",
    "เวลาเปิด",
    "เบอร์โทร",
    "เว็บไซต์",
    "เว็บ",
    "รีวิว",
    "ซื้อ",
    "โปรโมชั่น",
    "restaurant",
    "cafe",
    "hotel",
    "near me",
    "map",
    "website",
    "phone",
]

HISTORY_SEARCH_TOPICS = [
    "ประวัติศาสตร์",
    "ประวัติ",
    "สงคราม",
    "ราชวงศ์",
    "จักรวรรดิ",
    "อารยธรรม",
    "ยุค",
    "history",
    "historical",
    "civilization",
    "empire",
    "war",
]

EQUATION_SEARCH_TOPICS = [
    "สมการ",
    "สูตร",
    "ทฤษฎี",
    "กฎ",
    "คณิต",
    "คณิตศาสตร์",
    "ฟิสิกส์",
    "เคมี",
    "ชีวะ",
    "equation",
    "formula",
    "theorem",
    "law",
    "physics",
    "mathematics",
]

KNOWLEDGE_SEARCH_TOPICS = [
    "คืออะไร",
    "คือใคร",
    "ใครคือ",
    "หมายถึง",
    "ความหมาย",
    "ประวัติ",
    "อธิบาย",
    "สรุป",
    "แนวคิด",
    "หลักการ",
    "what is",
    "who is",
    "meaning",
    "history",
    "definition",
    "explain",
]

COMPLEX_QUESTION_SIGNALS = [
    "ทำไม",
    "อย่างไร",
    "เพราะอะไร",
    "อธิบาย",
    "สรุป",
    "วิเคราะห์",
    "แนะนำ",
    "เปรียบเทียบ",
    "difference",
    "compare",
    "why",
    "how",
    "explain",
    "analyze",
]

SEARCH_SUCCESS_VARIANTS = [
    {
        "audio": "audio01.wav",
        "text": "นี่คือผลลัพธ์ของการค้นหาค่ะ",
    },
    {
        "audio": "audio02.wav",
        "text": "เรียบร้อยแล้วค่ะ",
    },
    {
        "audio": "audio03.wav",
        "text": "Snowyหาข้อมูลมาให้แล้วค่ะอย่าลืมรีเช็คอีกรอบ เพื่อผลลัพท์ที่ดีกว่านะคะ",
    },
]

SEARCH_FAILURE_VARIANT = {
    "audio": "audio04.wav",
    "text": (
        "ลองค้นหาให้แล้วค่ะ แต่ตอนนี้ยังไม่พบผลลัพธ์ที่ชัดเจน "
        "ลองเพิ่มชื่อย่าน เขต หรือชื่อร้านที่ใกล้เคียงอีกนิดนะคะ"
    ),
}


def _request(method: str, url: str, **kwargs):
    session = requests.Session()
    session.trust_env = False
    return session.request(method=method, url=url, **kwargs)


class SearXngHTMLResultsParser(HTMLParser):
    def __init__(self, base_url: str, limit: int) -> None:
        super().__init__()
        self.base_url = base_url
        self.limit = limit
        self.results: List[Dict[str, str]] = []
        self._current: Dict[str, str] | None = None
        self._depth = 0
        self._capture_title = False
        self._capture_snippet = False
        self._title_buffer: List[str] = []
        self._snippet_buffer: List[str] = []
        self._image_url = ""

    def handle_starttag(self, tag: str, attrs: List[tuple[str, str | None]]) -> None:
        attrs_dict = {key: value or "" for key, value in attrs}
        class_tokens = attrs_dict.get("class", "").split()

        if self._current is None and tag in {"article", "div"} and any(token.startswith("result") for token in class_tokens):
            self._current = {"title": "", "uri": "", "snippet": ""}
            self._depth = 1
            self._title_buffer = []
            self._snippet_buffer = []
            self._capture_title = False
            self._capture_snippet = False
            self._image_url = ""
            return

        if self._current is None:
            return

        self._depth += 1

        if (
            tag == "a"
            and not self._current.get("uri")
            and attrs_dict.get("href")
            and not attrs_dict.get("href", "").startswith("#")
        ):
            self._current["uri"] = self._normalize_result_url(attrs_dict.get("href", ""))
            self._capture_title = True

        if tag in {"p", "div", "span"} and any(token in {"content", "description", "snippet"} for token in class_tokens):
            self._capture_snippet = True

        if tag == "img" and not self._image_url:
            candidate = attrs_dict.get("src") or attrs_dict.get("data-src") or attrs_dict.get("data-image")
            if candidate:
                self._image_url = self._normalize_result_url(candidate)

    def handle_endtag(self, tag: str) -> None:
        if self._current is None:
            return

        if tag == "a" and self._capture_title:
            self._capture_title = False

        if tag in {"p", "div", "span"} and self._capture_snippet:
            self._capture_snippet = False

        self._depth -= 1
        if self._depth <= 0:
            self._finalize_current()

    def handle_data(self, data: str) -> None:
        if self._current is None:
            return

        if self._capture_title:
            self._title_buffer.append(data)

        if self._capture_snippet:
            self._snippet_buffer.append(data)

    def _normalize_result_url(self, href: str) -> str:
        absolute = urljoin(f"{self.base_url}/", href)
        parsed = urlparse(absolute)
        params = parse_qs(parsed.query)
        redirected = params.get("url") or params.get("u") or params.get("target")
        if redirected:
            return redirected[0]
        return absolute

    def _finalize_current(self) -> None:
        if self._current is None:
            return

        title = unescape(" ".join(" ".join(self._title_buffer).split())).strip()
        snippet = unescape(" ".join(" ".join(self._snippet_buffer).split())).strip()
        uri = self._current.get("uri", "").strip()

        if title and uri and not uri.startswith(self.base_url):
            entry = {"title": title, "uri": uri, "snippet": snippet, "source": "searxng"}
            if self._image_url:
                entry["image"] = self._image_url
            self.results.append(entry)

        self._current = None
        self._depth = 0
        self._capture_title = False
        self._capture_snippet = False
        self._title_buffer = []
        self._snippet_buffer = []
        self._image_url = ""


class SearXngHTMLImagesParser(HTMLParser):
    def __init__(self, base_url: str, limit: int) -> None:
        super().__init__()
        self.base_url = base_url
        self.limit = limit
        self.images: List[Dict[str, str]] = []
        self._current: Dict[str, str] | None = None
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: List[tuple[str, str | None]]) -> None:
        attrs_dict = {key: value or "" for key, value in attrs}
        class_tokens = attrs_dict.get("class", "").split()

        if self._current is None and tag in {"article", "div"} and any(token.startswith("result") for token in class_tokens):
            self._current = {"src": "", "href": "", "alt": ""}
            self._depth = 1
            return

        if self._current is None:
            return

        self._depth += 1

        if tag == "a" and attrs_dict.get("href") and not self._current.get("href"):
            self._current["href"] = self._normalize_link(attrs_dict.get("href", ""))

        if tag == "img" and not self._current.get("src"):
            src = attrs_dict.get("src") or attrs_dict.get("data-src") or attrs_dict.get("data-image")
            if src:
                self._current["src"] = self._normalize_asset(src)
                self._current["alt"] = attrs_dict.get("alt", "").strip()

    def handle_endtag(self, tag: str) -> None:
        if self._current is None:
            return

        self._depth -= 1
        if self._depth <= 0:
            src = self._current.get("src", "").strip()
            if src and not src.startswith(self.base_url):
                self.images.append(
                    {
                        "src": src,
                        "href": self._current.get("href", "") or src,
                        "alt": self._current.get("alt", "").strip(),
                        "provider": "searxng",
                    }
                )
            self._current = None
            self._depth = 0

    def _normalize_asset(self, value: str) -> str:
        if value.startswith("//"):
            return f"https:{value}"
        return urljoin(f"{self.base_url}/", value)

    def _normalize_link(self, href: str) -> str:
        absolute = urljoin(f"{self.base_url}/", href)
        parsed = urlparse(absolute)
        params = parse_qs(parsed.query)
        redirected = params.get("url") or params.get("u") or params.get("target")
        if redirected:
            return redirected[0]
        return absolute


def normalize_user_text(text: str) -> str:
    normalized = unicodedata.normalize("NFC", str(text or ""))
    normalized = normalized.lstrip("\u0e47\u0e48\u0e49\u0e4a\u0e4b")
    return normalized.strip()


def strip_search_prefix(text: str) -> str:
    cleaned = " ".join(normalize_user_text(text).split())
    if not cleaned:
        return ""

    cleaned = re.sub(
        r"^(ค้นหา|ค้นข้อมูล|หาข้อมูล|หาให้หน่อย|หาหน่อย|ช่วยหา|ช่วยค้น|ค้นจากเว็บ|หาบนเว็บ|หาในเว็บ|ค้นในเว็บ|search for|search it|search|look up|lookup|google)\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    return cleaned


def has_search_intent(user_text: str) -> bool:
    text = normalize_user_text(user_text).lower()
    return any(keyword in text for keyword in SEARCH_KEYWORDS)


def _keyword_hits(text: str, keywords: List[str]) -> int:
    return sum(1 for keyword in keywords if keyword in text)


def is_timely_query(user_text: str) -> bool:
    text = normalize_user_text(user_text).lower()
    return _keyword_hits(text, TIMELY_SEARCH_TOPICS) >= 1


def is_knowledge_query(user_text: str) -> bool:
    text = normalize_user_text(user_text).lower()
    if not text:
        return False

    if any(keyword in text for keyword in ["wiki", "wikipedia", "สารานุกรม"]):
        return True

    timely_hits = _keyword_hits(text, TIMELY_SEARCH_TOPICS)
    web_hits = _keyword_hits(text, WEB_SEARCH_TOPICS)
    knowledge_hits = _keyword_hits(text, KNOWLEDGE_SEARCH_TOPICS)
    history_hits = _keyword_hits(text, HISTORY_SEARCH_TOPICS)
    equation_hits = _keyword_hits(text, EQUATION_SEARCH_TOPICS)
    complex_hits = _keyword_hits(text, COMPLEX_QUESTION_SIGNALS)

    if (history_hits >= 1 or equation_hits >= 1) and timely_hits == 0 and web_hits == 0:
        return True

    if knowledge_hits >= 1 and timely_hits == 0 and web_hits == 0:
        return True

    if has_search_intent(text) and timely_hits == 0 and web_hits == 0 and len(text) <= 84 and complex_hits <= 1:
        return True

    return False


def should_use_search(user_text: str, force_search: bool = False) -> bool:
    text = normalize_user_text(user_text).lower()
    if not text:
        return False

    if force_search:
        return True

    if has_search_intent(text):
        return True

    timely_hits = _keyword_hits(text, TIMELY_SEARCH_TOPICS)
    web_hits = _keyword_hits(text, WEB_SEARCH_TOPICS)
    history_hits = _keyword_hits(text, HISTORY_SEARCH_TOPICS)
    equation_hits = _keyword_hits(text, EQUATION_SEARCH_TOPICS)
    knowledge_hits = _keyword_hits(text, KNOWLEDGE_SEARCH_TOPICS)
    complex_hits = _keyword_hits(text, COMPLEX_QUESTION_SIGNALS)

    if timely_hits >= 1:
        return True

    if web_hits >= 1:
        return True

    if history_hits >= 1 or equation_hits >= 1:
        return True

    if is_knowledge_query(text):
        return True

    if len(text) >= 150:
        return True

    if text.count("?") >= 2:
        return True

    if complex_hits >= 2 and len(text) >= 52:
        return True

    if knowledge_hits >= 2 and len(text) >= 32:
        return True

    if len(text) >= 60 and any(token in text for token in [" หรือ ", " เทียบ ", " vs ", "compare"]):
        return True

    return False


def choose_search_route(user_text: str, force_search: bool = False) -> str:
    if is_knowledge_query(user_text):
        return "mediawiki"

    if SEARXNG_BASE_URLS:
        return "searxng"

    return "mediawiki"


def allow_mediawiki_fallback(user_text: str, force_search: bool = False) -> bool:
    text = normalize_user_text(user_text).lower()
    if not text:
        return False

    if is_knowledge_query(text):
        return True

    if _keyword_hits(text, WEB_SEARCH_TOPICS) >= 1:
        return False

    if is_timely_query(text):
        return False

    if has_search_intent(text):
        return True

    if force_search:
        return True

    return _keyword_hits(text, KNOWLEDGE_SEARCH_TOPICS + HISTORY_SEARCH_TOPICS + EQUATION_SEARCH_TOPICS) >= 1


def build_provider_plan(user_text: str, force_search: bool = False) -> List[str]:
    if is_knowledge_query(user_text):
        return ["mediawiki"]

    if is_timely_query(user_text):
        return ["searxng"] if SEARXNG_BASE_URLS else ["mediawiki"]

    providers: List[str] = []
    if SEARXNG_BASE_URLS:
        providers.append("searxng")

    if allow_mediawiki_fallback(user_text, force_search=force_search) or not providers:
        providers.append("mediawiki")

    deduped: List[str] = []
    for provider in providers:
        if provider not in deduped:
            deduped.append(provider)
    return deduped or ["mediawiki"]


def provider_display_name(provider: str) -> str:
    normalized = str(provider or "").strip().lower()
    if normalized == "searxng":
        return "Web Search"
    if normalized == "mediawiki":
        return "Wikipedia"
    return "Search"


def select_search_voice_variant(success: bool) -> Dict[str, str]:
    if success:
        return random.choice(SEARCH_SUCCESS_VARIANTS)
    return dict(SEARCH_FAILURE_VARIANT)


FORMULA_FALLBACKS = [
    (("พีทาโกรัส", "pythagorean"), "a^2 + b^2 = c^2"),
    (("โอห์ม", "ohm"), "V = IR"),
    (("นิวตัน", "newton"), "F = ma"),
    (("ไอน์สไตน์", "einstein", "mass energy"), "E = mc^2"),
    (("ชโรดิงเงอร์", "schrodinger", "schrödinger"), "iħ ∂Ψ/∂t = ĤΨ"),
    (("แก๊สอุดมคติ", "ideal gas"), "PV = nRT"),
    (("ควอดราติก", "quadratic"), "x = (-b ± √(b^2 - 4ac)) / 2a"),
    (("พื้นที่วงกลม", "area of a circle"), "A = πr^2"),
    (("เส้นรอบวง", "circumference"), "C = 2πr"),
]

FORMULA_PATTERN = re.compile(
    r"([A-Za-zΑ-Ωα-ωΔΩΨψϕπσγχμħ∂0-9]"
    r"[A-Za-zΑ-Ωα-ωΔΩΨψϕπσγχμħ∂0-9\s^_*/+\-().,√∫πλ±≤≥≈∝]{0,60}"
    r"[=≈∝]"
    r"[A-Za-zΑ-Ωα-ωΔΩΨψϕπσγχμħ∂0-9\s^_*/+\-().,√∫πλ±≤≥≈∝]{1,80})"
)


def _join_provider_names(provider_names: List[str]) -> str:
    unique_names = []
    for provider_name in provider_names:
        if provider_name and provider_name not in unique_names:
            unique_names.append(provider_name)

    if not unique_names:
        return "Search"
    if len(unique_names) == 1:
        return unique_names[0]
    if len(unique_names) == 2:
        return f"{unique_names[0]} และ {unique_names[1]}"
    return f"{', '.join(unique_names[:-1])} และ {unique_names[-1]}"


def _clean_summary_text(text: str) -> str:
    cleaned = " ".join(str(text or "").split()).strip()
    cleaned = re.sub(r"\[[^\]]+\]", "", cleaned)
    cleaned = cleaned.strip(" -—–|,:;")
    return cleaned


def _trim_summary_text(text: str, max_length: int = 340) -> str:
    cleaned = _clean_summary_text(text)
    if len(cleaned) <= max_length:
        return cleaned

    window = cleaned[:max_length]
    cut = max(window.rfind(". "), window.rfind("! "), window.rfind("? "), window.rfind(" "))
    if cut < max_length // 2:
        cut = max_length
    return window[:cut].rstrip(" ,;:") + "..."


def _extract_formula_candidate(query: str, results: List[Dict[str, str]]) -> str:
    query_text = normalize_user_text(query).lower()
    if _keyword_hits(query_text, EQUATION_SEARCH_TOPICS) == 0:
        return ""

    for item in results[:5]:
        haystack = " ".join(
            [
                str(item.get("title", "")).strip(),
                str(item.get("snippet", "")).strip(),
            ]
        )
        for match in FORMULA_PATTERN.findall(haystack):
            candidate = _clean_summary_text(match)
            if candidate and "http" not in candidate.lower():
                return candidate

    for keywords, formula in FORMULA_FALLBACKS:
        if any(keyword in query_text for keyword in keywords):
            return formula

    return ""


def _build_overview_paragraph(query: str, providers: List[str], results: List[Dict[str, str]]) -> str:
    safe_query = " ".join((query or "").split()).strip() or "หัวข้อนี้"
    provider_names = [provider_display_name(provider) for provider in providers if provider]
    provider_text = _join_provider_names(provider_names)
    formula = _extract_formula_candidate(safe_query, results)

    if not results:
        paragraph = (
            f"ตอนนี้ยังไม่พบผลลัพธ์ที่ชัดเจนสำหรับ “{safe_query}” จาก {provider_text} "
            "ลองเพิ่มชื่อเฉพาะ เช่น ย่าน เขต จังหวัด ชื่อเต็มของหัวข้อ หรือช่วงเวลาให้ชัดขึ้นอีกนิดค่ะ"
        )
        if formula:
            paragraph += f" สูตรหรือสมการที่เกี่ยวข้องคือ `{formula}`."
        return paragraph

    primary = results[0]
    primary_title = _clean_summary_text(str(primary.get("title", "")).strip())
    snippets: List[str] = []
    for item in results[:3]:
        snippet = _clean_summary_text(str(item.get("snippet", "")).strip())
        if snippet and snippet not in snippets:
            snippets.append(snippet)

    paragraph_parts: List[str] = [f"จาก {provider_text} ผลลัพธ์เกี่ยวกับ “{safe_query}”"]

    if primary_title:
        paragraph_parts.append(f"ชี้ไปที่ {primary_title}")

    if snippets:
        paragraph_parts.append(f"และสรุปได้ว่า {snippets[0]}")
        if len(snippets) > 1:
            paragraph_parts.append(f"ข้อมูลที่พบเพิ่มเติมระบุว่า {snippets[1]}")
    else:
        paragraph_parts.append("และมีผลลัพธ์ที่เกี่ยวข้องหลายแหล่งให้ตรวจสอบต่อได้")

    if formula:
        paragraph_parts.append(f"สมการหรือสูตรที่เกี่ยวข้องคือ `{formula}`")

    overview = " ".join(part.strip() for part in paragraph_parts if part.strip()).strip()
    if overview and overview[-1] not in ".!?":
        overview += "."
    return _trim_summary_text(overview, max_length=420)


def build_search_overview_markdown(
    query: str,
    providers: List[str],
    results: List[Dict[str, str]],
) -> str:
    safe_query = " ".join((query or "").split()).strip() or "-"
    provider_names = [provider_display_name(provider) for provider in providers if provider]
    if not provider_names:
        provider_names = ["Search"]

    overview_paragraph = _build_overview_paragraph(safe_query, providers, results)
    lines = ["## Overview", "", overview_paragraph]

    if not results:
        return "\n".join(lines).strip()

    lines.extend(["", "### Highlights"])

    for index, item in enumerate(results[:5], 1):
        title = str(item.get("title", "")).strip() or f"Result {index}"
        uri = str(item.get("uri", "")).strip()
        snippet = " ".join(str(item.get("snippet", "")).split()).strip()
        source = provider_display_name(item.get("source", ""))
        detail = f"แหล่งที่มา: {source}"
        if snippet:
            detail = f"{detail} — {snippet}"
        lines.append(f"{index}. [{title}]({uri}) — {detail}")

    return "\n".join(lines).strip()


def generate_search_query(user_text: str, recent_history: List[Dict[str, str]] | None = None) -> str:
    cleaned_text = strip_search_prefix(user_text) or " ".join(normalize_user_text(user_text).split())
    if not cleaned_text:
        return ""

    if not GROQ_API_KEY:
        return cleaned_text

    history = recent_history or []
    compact_history = "\n".join(
        f"{entry.get('role', 'user')}: {entry.get('content', '').strip()}"
        for entry in history[-4:]
        if entry.get("content")
    )

    url = f"{GROQ_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": SEARCH_LLM_MODEL,
        "temperature": 0.1,
        "max_tokens": 48,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Rewrite the user's request into a concise search query. "
                    "Keep the main entities, topic, and any time constraint. "
                    "Return only the query text with no explanation."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Conversation context:\n{compact_history or '-'}\n\n"
                    f"User request:\n{cleaned_text}"
                ),
            },
        ],
    }

    try:
        with Spinner("Generating search query"):
            response = _request("POST", url, headers=headers, json=body, timeout=SEARCH_QUERY_TIMEOUT)
            response.raise_for_status()
            data = response.json()
    except Exception:
        return cleaned_text

    query = data["choices"][0]["message"]["content"].strip()
    query = re.sub(r"\s+", " ", query).strip().strip('"').strip("'")
    query = strip_search_prefix(query)
    return query or cleaned_text


def _normalize_image_url(url: str) -> str:
    cleaned = str(url or "").strip()
    if cleaned.startswith("//"):
        return f"https:{cleaned}"
    return cleaned


def _normalize_search_results(items: List[Dict[str, Any]], limit: int) -> List[Dict[str, str]]:
    results = []
    for item in items[:limit]:
        title = str(item.get("title", "")).strip()
        url = str(item.get("url", "") or item.get("uri", "")).strip()
        snippet = str(item.get("content", "") or item.get("snippet", "")).strip()
        if title and url:
            entry = {
                "title": title,
                "uri": url,
                "snippet": snippet,
                "source": str(item.get("source", "searxng")).strip() or "searxng",
            }
            image = _normalize_image_url(
                str(
                    item.get("image", "")
                    or item.get("img_src", "")
                    or item.get("thumbnail_src", "")
                    or item.get("thumbnail", "")
                )
            )
            if image:
                entry["image"] = image
            results.append(entry)
    return results


def _parse_searxng_html(html_text: str, base_url: str, limit: int) -> List[Dict[str, str]]:
    parser = SearXngHTMLResultsParser(base_url=base_url, limit=limit)
    parser.feed(html_text)
    return parser.results[:limit]


def _parse_searxng_html_images(html_text: str, base_url: str, limit: int) -> List[Dict[str, str]]:
    parser = SearXngHTMLImagesParser(base_url=base_url, limit=limit)
    parser.feed(html_text)
    return parser.images[:limit]


def _dedupe_results(results: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
    unique: List[Dict[str, str]] = []
    seen = set()
    for result in results:
        uri = str(result.get("uri", "")).strip()
        if not uri or uri in seen:
            continue
        seen.add(uri)
        unique.append(result)
        if len(unique) >= limit:
            break
    return unique


def _dedupe_images(images: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
    unique: List[Dict[str, str]] = []
    seen = set()
    for image in images:
        src = _normalize_image_url(image.get("src", ""))
        if not src or src in seen:
            continue
        seen.add(src)
        entry = {
            "src": src,
            "href": str(image.get("href", "")).strip() or src,
            "alt": str(image.get("alt", "")).strip(),
            "provider": str(image.get("provider", "")).strip() or "search",
        }
        unique.append(entry)
        if len(unique) >= limit:
            break
    return unique


def _extract_images_from_results(results: List[Dict[str, str]], limit: int) -> List[Dict[str, str]]:
    images = []
    for result in results:
        image = _normalize_image_url(result.get("image", ""))
        if not image:
            continue
        images.append(
            {
                "src": image,
                "href": str(result.get("uri", "")).strip() or image,
                "alt": str(result.get("title", "")).strip(),
                "provider": str(result.get("source", "")).strip() or "search",
            }
        )
    return _dedupe_images(images, limit)


def searxng_search(query: str, limit: int = SEARCH_RESULT_LIMIT) -> List[Dict[str, str]]:
    if not SEARXNG_BASE_URLS:
        return []

    json_headers = {
        "Accept": "application/json",
        "User-Agent": WIKIMEDIA_USER_AGENT,
    }
    html_headers = {
        "Accept": "text/html,application/xhtml+xml",
        "User-Agent": WIKIMEDIA_USER_AGENT,
    }
    json_attempts = [
        {
            "q": query,
            "format": "json",
            "safesearch": 0,
            "categories": "general",
        },
        {
            "q": query,
            "format": "json",
            "safesearch": 0,
        },
    ]
    html_attempts = [
        {
            "q": query,
            "safesearch": 0,
            "categories": "general",
        },
        {
            "q": query,
            "safesearch": 0,
        },
    ]

    with Spinner("Searching SearXNG"):
        for base_url in SEARXNG_BASE_URLS:
            for params in json_attempts:
                try:
                    response = _request(
                        "GET",
                        f"{base_url}/search",
                        headers=json_headers,
                        params=params,
                        timeout=SEARCH_PROVIDER_TIMEOUT,
                    )
                    response.raise_for_status()
                    data = response.json()
                except Exception:
                    continue

                results = _normalize_search_results(data.get("results", []), limit)
                if results:
                    return results

            for params in html_attempts:
                try:
                    response = _request(
                        "GET",
                        f"{base_url}/search",
                        headers=html_headers,
                        params=params,
                        timeout=SEARCH_PROVIDER_TIMEOUT,
                    )
                    response.raise_for_status()
                    results = _parse_searxng_html(response.text, base_url, limit)
                except Exception:
                    continue

                if results:
                    return results

    return []


def searxng_image_search(query: str, limit: int = 3) -> List[Dict[str, str]]:
    if not SEARXNG_BASE_URLS:
        return []

    json_headers = {
        "Accept": "application/json",
        "User-Agent": WIKIMEDIA_USER_AGENT,
    }
    html_headers = {
        "Accept": "text/html,application/xhtml+xml",
        "User-Agent": WIKIMEDIA_USER_AGENT,
    }
    json_attempts = [
        {"q": query, "format": "json", "categories": "images", "safesearch": 0},
        {"q": query, "format": "json", "safesearch": 0},
    ]
    html_attempts = [
        {"q": query, "categories": "images", "safesearch": 0},
        {"q": query, "safesearch": 0},
    ]

    for base_url in SEARXNG_BASE_URLS:
        for params in json_attempts:
            try:
                response = _request(
                    "GET",
                    f"{base_url}/search",
                    headers=json_headers,
                    params=params,
                    timeout=SEARCH_PROVIDER_TIMEOUT,
                )
                response.raise_for_status()
                data = response.json()
            except Exception:
                continue

            images = []
            for item in data.get("results", [])[: max(limit * 3, limit)]:
                src = _normalize_image_url(
                    str(item.get("img_src", "") or item.get("thumbnail_src", "") or item.get("thumbnail", ""))
                )
                href = str(item.get("url", "") or item.get("source_url", "") or item.get("img_src", "")).strip()
                title = str(item.get("title", "") or item.get("content", "")).strip()
                if src:
                    images.append(
                        {
                            "src": src,
                            "href": href or src,
                            "alt": title,
                            "provider": "searxng",
                        }
                    )
            deduped = _dedupe_images(images, limit)
            if deduped:
                return deduped

        for params in html_attempts:
            try:
                response = _request(
                    "GET",
                    f"{base_url}/search",
                    headers=html_headers,
                    params=params,
                    timeout=SEARCH_PROVIDER_TIMEOUT,
                )
                response.raise_for_status()
                images = _parse_searxng_html_images(response.text, base_url, limit)
            except Exception:
                continue

            deduped = _dedupe_images(images, limit)
            if deduped:
                return deduped

    return []


def _wikipedia_search_single(query: str, api_url: str, limit: int = SEARCH_RESULT_LIMIT) -> List[Dict[str, str]]:
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrlimit": max(1, min(limit, 10)),
        "prop": "extracts|info|pageimages",
        "inprop": "url",
        "exintro": 1,
        "explaintext": 1,
        "exsentences": 2,
        "pithumbsize": 640,
        "format": "json",
        "origin": "*",
    }
    headers = {"User-Agent": WIKIMEDIA_USER_AGENT}

    response = _request("GET", api_url, headers=headers, params=params, timeout=SEARCH_PROVIDER_TIMEOUT)
    response.raise_for_status()
    data = response.json()

    pages = list((data.get("query", {}) or {}).get("pages", {}).values())
    pages.sort(key=lambda entry: int(entry.get("index", 10**9)))

    results = []
    for page in pages[:limit]:
        title = str(page.get("title", "")).strip()
        url = str(page.get("fullurl", "")).strip()
        snippet = str(page.get("extract", "")).strip()
        if title and url:
            entry = {"title": title, "uri": url, "snippet": snippet, "source": "mediawiki"}
            image = _normalize_image_url(str((page.get("thumbnail") or {}).get("source", "")))
            if image:
                entry["image"] = image
            results.append(entry)
    return results


def wikipedia_search(query: str, limit: int = SEARCH_RESULT_LIMIT) -> List[Dict[str, str]]:
    endpoints = [
        "https://th.wikipedia.org/w/api.php",
        "https://en.wikipedia.org/w/api.php",
    ]

    with Spinner("Searching MediaWiki fallback"):
        for api_url in endpoints:
            try:
                results = _wikipedia_search_single(query, api_url, limit=limit)
            except Exception:
                results = []
            if results:
                return results

    return []


def wikipedia_image_search(query: str, limit: int = 3) -> List[Dict[str, str]]:
    images = []
    for result in wikipedia_search(query, limit=max(limit, 4)):
        image = _normalize_image_url(result.get("image", ""))
        if not image:
            continue
        images.append(
            {
                "src": image,
                "href": str(result.get("uri", "")).strip() or image,
                "alt": str(result.get("title", "")).strip(),
                "provider": "mediawiki",
            }
        )
    return _dedupe_images(images, limit)


def search_web(
    user_text: str,
    query: str,
    limit: int = SEARCH_RESULT_LIMIT,
    force_search: bool = False,
) -> Dict[str, Any]:
    query = " ".join((query or "").split())
    if not query:
        return {"provider": "", "providers": [], "results": [], "images": []}

    provider_plan = build_provider_plan(user_text, force_search=force_search)
    provider_map = {
        "searxng": searxng_search,
        "mediawiki": wikipedia_search,
    }

    collected_results: List[Dict[str, str]] = []
    providers_used: List[str] = []

    for provider_name in provider_plan:
        provider_fn = provider_map.get(provider_name)
        if provider_fn is None:
            continue

        try:
            provider_results = provider_fn(query, limit=limit)
        except Exception:
            provider_results = []

        if provider_results:
            providers_used.append(provider_name)
            for result in provider_results:
                result.setdefault("source", provider_name)
            collected_results.extend(provider_results)

    combined_limit = limit if len(provider_plan) <= 1 else max(limit + 3, limit * 2)
    results = _dedupe_results(collected_results, combined_limit)

    images = _extract_images_from_results(results, 3)
    if len(images) < 3 and "searxng" in provider_plan:
        images.extend(searxng_image_search(query, limit=3 - len(images)))
        images = _dedupe_images(images, 3)
    if len(images) < 3 and "mediawiki" in provider_plan:
        images.extend(wikipedia_image_search(query, limit=3 - len(images)))
        images = _dedupe_images(images, 3)

    primary_provider = providers_used[0] if providers_used else (provider_plan[0] if provider_plan else "")
    return {
        "provider": primary_provider,
        "providers": providers_used or provider_plan,
        "results": results,
        "images": images,
    }


def answer_from_search_results(
    user_text: str,
    query: str,
    results: List[Dict[str, str]],
    recent_history: List[Dict[str, str]] | None = None,
) -> str:
    if not results:
        return ""

    if not GROQ_API_KEY:
        top = results[0]
        return f"{top['title']}: {top.get('snippet', '')}".strip()

    compact_results = "\n\n".join(
        f"[{index}] {item['title']}\nURL: {item['uri']}\nSnippet: {item.get('snippet', '')}"
        for index, item in enumerate(results, 1)
    )
    compact_history = "\n".join(
        f"{entry.get('role', 'user')}: {entry.get('content', '').strip()}"
        for entry in (recent_history or [])[-4:]
        if entry.get("content")
    )

    url = f"{GROQ_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    body = {
        "model": SEARCH_LLM_MODEL,
        "temperature": 0.2,
        "max_tokens": 420,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are Snowy.ai. Answer in Thai. "
                    "Be concise, clear, and complete enough to not feel cut off. "
                    "Do not use emoji. "
                    "If the answer is uncertain, say so briefly. "
                    "Use only the provided search results."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Conversation context:\n{compact_history or '-'}\n\n"
                    f"Original user question:\n{user_text}\n\n"
                    f"Generated search query:\n{query}\n\n"
                    f"Search results:\n{compact_results}"
                ),
            },
        ],
    }

    with Spinner("Summarizing search results"):
        response = _request("POST", url, headers=headers, json=body, timeout=SEARCH_SUMMARY_TIMEOUT)
        response.raise_for_status()
        data = response.json()

    return data["choices"][0]["message"]["content"].strip()


def maybe_search(
    user_text: str,
    recent_history: List[Dict[str, str]] | None = None,
    force_search: bool = False,
) -> Dict[str, Any]:
    explicit_search = force_search or has_search_intent(user_text)

    if not should_use_search(user_text, force_search=force_search):
        return {
            "used": False,
            "status": "idle",
            "provider": "",
            "providers": [],
            "query": "",
            "results": [],
            "images": [],
            "overview_markdown": "",
            "voice_static_file": "",
            "assistant_text": "",
        }

    query = generate_search_query(user_text, recent_history=recent_history)
    search_result = search_web(user_text, query, force_search=force_search)
    results = search_result.get("results", [])
    provider = str(search_result.get("provider", ""))
    providers = list(search_result.get("providers", []))
    images = list(search_result.get("images", []))
    overview_markdown = build_search_overview_markdown(query, providers, results)
    if not results:
        voice_variant = select_search_voice_variant(success=False)
        return {
            "used": True,
            "status": "empty",
            "provider": provider,
            "providers": providers,
            "query": query,
            "results": [],
            "images": images,
            "overview_markdown": overview_markdown,
            "voice_static_file": voice_variant["audio"],
            "assistant_text": voice_variant["text"],
        }

    voice_variant = select_search_voice_variant(success=True)
    return {
        "used": True,
        "status": "success",
        "provider": provider,
        "providers": providers,
        "query": query,
        "results": results,
        "images": images,
        "overview_markdown": overview_markdown,
        "voice_static_file": voice_variant["audio"],
        "assistant_text": voice_variant["text"],
    }
