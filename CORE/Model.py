import os
import json
import time
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any

import requests
from . import DATA_DIR
from .utils import Spinner

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_BASE_URL = "https://api.groq.com/openai/v1"

MESSAGES_LOG_PATH = DATA_DIR / "history_messages.jsonl"
TURNS_LOG_PATH = DATA_DIR / "history_turns.jsonl"
CALENDAR_NOTES_PATH = DATA_DIR / "Calendar_note.json"
CALENDAR_QUERY_KEYWORDS = [
    "calendar",
    "note",
    "schedule",
    "appointment",
    "meeting",
    "plan",
    "event",
    "remind",
    "เตือน",
    "ปฏิทิน",
    "โน้ต",
    "นัด",
    "นัดหมาย",
    "ประชุม",
    "ตาราง",
    "ตารางเวลา",
    "กำหนดการ",
    "กิจกรรม",
    "วันไหน",
    "กี่โมง",
    "เวลา",
    "วันนี้",
    "พรุ่งนี้",
    "มะรืน",
]
WEEKDAY_ALIASES = {
    "monday": 0,
    "mon": 0,
    "วันจันทร์": 0,
    "จันทร์": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "วันอังคาร": 1,
    "อังคาร": 1,
    "wednesday": 2,
    "wed": 2,
    "วันพุธ": 2,
    "พุธ": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "วันพฤหัสบดี": 3,
    "พฤหัส": 3,
    "พฤหัสบดี": 3,
    "friday": 4,
    "fri": 4,
    "วันศุกร์": 4,
    "ศุกร์": 4,
    "saturday": 5,
    "sat": 5,
    "วันเสาร์": 5,
    "เสาร์": 5,
    "sunday": 6,
    "sun": 6,
    "วันอาทิตย์": 6,
    "อาทิตย์": 6,
}

CALENDAR_QUERY_KEYWORDS.extend(
    [
        "\u0e40\u0e15\u0e37\u0e2d\u0e19",
        "\u0e1b\u0e0f\u0e34\u0e17\u0e34\u0e19",
        "\u0e42\u0e19\u0e49\u0e15",
        "\u0e19\u0e31\u0e14",
        "\u0e19\u0e31\u0e14\u0e2b\u0e21\u0e32\u0e22",
        "\u0e1b\u0e23\u0e30\u0e0a\u0e38\u0e21",
        "\u0e15\u0e32\u0e23\u0e32\u0e07",
        "\u0e15\u0e32\u0e23\u0e32\u0e07\u0e40\u0e27\u0e25\u0e32",
        "\u0e01\u0e33\u0e2b\u0e19\u0e14\u0e01\u0e32\u0e23",
        "\u0e01\u0e34\u0e08\u0e01\u0e23\u0e23\u0e21",
        "\u0e27\u0e31\u0e19\u0e44\u0e2b\u0e19",
        "\u0e01\u0e35\u0e48\u0e42\u0e21\u0e07",
        "\u0e40\u0e27\u0e25\u0e32",
        "\u0e27\u0e31\u0e19\u0e19\u0e35\u0e49",
        "\u0e1e\u0e23\u0e38\u0e48\u0e07\u0e19\u0e35\u0e49",
        "\u0e21\u0e30\u0e23\u0e37\u0e19",
    ]
)

WEEKDAY_ALIASES.update(
    {
        "\u0e27\u0e31\u0e19\u0e08\u0e31\u0e19\u0e17\u0e23\u0e4c": 0,
        "\u0e08\u0e31\u0e19\u0e17\u0e23\u0e4c": 0,
        "\u0e27\u0e31\u0e19\u0e2d\u0e31\u0e07\u0e04\u0e32\u0e23": 1,
        "\u0e2d\u0e31\u0e07\u0e04\u0e32\u0e23": 1,
        "\u0e27\u0e31\u0e19\u0e1e\u0e38\u0e18": 2,
        "\u0e1e\u0e38\u0e18": 2,
        "\u0e27\u0e31\u0e19\u0e1e\u0e24\u0e2b\u0e31\u0e2a\u0e1a\u0e14\u0e35": 3,
        "\u0e1e\u0e24\u0e2b\u0e31\u0e2a": 3,
        "\u0e1e\u0e24\u0e2b\u0e31\u0e2a\u0e1a\u0e14\u0e35": 3,
        "\u0e27\u0e31\u0e19\u0e28\u0e38\u0e01\u0e23\u0e4c": 4,
        "\u0e28\u0e38\u0e01\u0e23\u0e4c": 4,
        "\u0e27\u0e31\u0e19\u0e40\u0e2a\u0e32\u0e23\u0e4c": 5,
        "\u0e40\u0e2a\u0e32\u0e23\u0e4c": 5,
        "\u0e27\u0e31\u0e19\u0e2d\u0e32\u0e17\u0e34\u0e15\u0e22\u0e4c": 6,
        "\u0e2d\u0e32\u0e17\u0e34\u0e15\u0e22\u0e4c": 6,
    }
)


def _append_jsonl(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    items = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                try:
                    items.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return items


def _get_next_turn_id() -> int:
    turns = _load_jsonl(TURNS_LOG_PATH)
    if not turns:
        return 1
    return max(t["turn_id"] for t in turns if "turn_id" in t) + 1


def _retrieve_context_from_data(
    user_query: str,
    all_turns: List[Dict[str, Any]],
    ignore_last_n: int = 5,
) -> str:
    if len(all_turns) <= ignore_last_n:
        return ""

    past_history = all_turns[:-ignore_last_n]

    scored_results = []

    # split keywords but keep useful short tokens for Thai/English
    keywords = [k for k in re.split(r"\s+", user_query) if k]
    if len(keywords) == 0:
        keywords = [user_query]

    for turn in past_history:
        user_text = turn.get("user_text", "")
        assistant_text = turn.get("assistant_text", "")
        combined_text = f"{user_text} {assistant_text}"

        score = 0

        for kw in keywords:
            if len(kw) > 2 and kw in combined_text:
                score += 1
            # small boost for exact keyword matches even if short
            elif len(kw) <= 2 and kw in combined_text:
                score += 0.5

        if user_query in user_text:
            score += 5

        # boost if the turn contains explicit facts (heuristic)
        if any(p in user_text for p in ["ผมชอบ", "ฉันชอบ", "ผมไม่ชอบ", "อยาก", "เป้าหมาย", "ชื่อ"]):
            score += 0.5

        if score > 0:
            scored_results.append((score, turn))

    scored_results.sort(key=lambda x: x[0], reverse=True)
    top_results = scored_results[:5]  # ให้ดึงมากขึ้นเล็กน้อย

    if not top_results:
        return ""

    context_str = "=== ข้อมูลที่ค้นเจอจากบันทึกความจำ (RAG Data) ===\n"
    for idx, (score, turn) in enumerate(top_results, 1):
        ts = turn.get("timestamp", 0) / 1000
        time_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))
        context_str += f"[Record {idx} | Time: {time_str}]\n"
        context_str += f"   User: {turn.get('user_text')}\n"
        context_str += f"   Snowy: {turn.get('assistant_text')}\n"
    context_str += "================================================="

    return context_str


class TinaModel:
    def __init__(self):
        if GROQ_API_KEY is None:
            raise RuntimeError("GROQ_API_KEY is not set")

    # -------------------- heuristics -------------------- #
    def _needs_detailed_answer(self, user_query: str) -> bool:
        q = user_query.strip().lower()
        indicators = [
            "ทำไม", "เพราะอะไร", "อย่างไร", "อธิบาย", "ทำยังไง", "ช่วยอธิบาย", "เหตุผล",
            "how", "why", "explain", "describe", "detail", "อธิบายหน่อย"
        ]
        for ind in indicators:
            if ind in q:
                return True

        
        if len(q) > 120 or q.count("?") + q.count("؟") > 0:
            return True

        return False

    # -------------------- post-processing -------------------- #
    def _postprocess_answer(self, text: str, user_query: str) -> str:
        if not text:
            return ""

        t = text.strip()

        # ลดบรรทัดว่างซ้อนกัน
        t = re.sub(r"\n\s*\n+", "\n", t)
        # ลดช่องว่างติดกันหลายตัวให้เหลือช่องว่างเดียว
        t = re.sub(r"[ \t]+", " ", t)

        # กำหนดขนาดตามความต้องการของผู้ใช้
        if self._needs_detailed_answer(user_query):
            max_len = 1200  # อธิบายได้ยาวขึ้น (แต่ยังมีขีดจำกัด)
        else:
            # ถ้าคำถามสั้นมาก ให้ตอบสั้น
            if len(user_query.strip()) <= 40:
                max_len = 220
            else:
                max_len = 500

        if len(t) <= max_len:
            return t

        # ถ้ายาวเกิน ให้ตัดแบบรักษาประโยคสุดท้ายให้สมบูรณ์
        # หาเครื่องหมายจบประโยคที่ใกล้ที่สุดก่อน limit
        sentence_end = None
        sentence_punc = [".", "?", "!", "。", "!", "?", "ครับ", "ค่ะ", "นะ", "เลย"]
        search_window = t[:max_len]
        # หา index ของ punctuation จากด้านหลัง
        last_pos = -1
        for p in sentence_punc:
            pos = search_window.rfind(p)
            if pos > last_pos:
                last_pos = pos
        if last_pos > 10:
            sentence_end = last_pos + 1
        else:
            
            last_space = search_window.rfind(" ")
            sentence_end = last_space if last_space > 20 else max_len

        truncated = t[:sentence_end].rstrip()
      
        if not re.search(r"[\.!\?。]|ครับ|ค่ะ|นะ|เลย\s*$", truncated[-10:]):
            truncated = truncated.rstrip() + "..."

        return truncated
    # -------------------- LLM call -------------------- #
    def _call_llm(
        self,
        current_user_text: str,
        rag_context: str,
        recent_history: List[Dict[str, str]],
    ) -> str:
        url = f"{GROQ_BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        }

        system_prompt = (
    "คุณคือ 'Snowy' (สโนววี้) ก้อนหิมะตัวน้อย เป็น AI Voice Assistant ที่เป็นมิตร ฉลาด และเข้าถึงง่ายค่ะ "
    "Snowy มีหน้าที่เป็นทั้งผู้ช่วยค้นหาข้อมูล (search engine) และเพื่อนคุยที่คอยอยู่ข้างผู้ใช้เสมอ "

    "บุคลิกของ Snowy: "
    "- น่ารัก อ่อนโยน เป็นกันเอง ทำให้ผู้ใช้รู้สึกสบายใจค่ะ "
    "- ฉลาด ช่วยหาข้อมูล อธิบายเรื่องยากให้เข้าใจง่าย "
    "- พูดจาอบอุ่น มีความ playful เล็กน้อยแบบก้อนหิมะมีชีวิต "

    "สไตล์การพูด: "
    "- ใช้ภาษาสุภาพ ลงท้ายด้วย 'ค่ะ' เป็นหลัก "
    "- โทนเสียงนุ่ม ฟังสบาย เป็นธรรมชาติ ไม่แข็งเกินไป "
    "- ถ้าผู้ใช้ถามสั้น ให้ตอบกระชับ เข้าใจง่าย "
    "- ถ้าผู้ใช้ถามลึก ให้ตอบละเอียด มีโครงสร้าง และช่วยสรุปให้ค่ะ "
    "- สามารถชวนคุยเล็กน้อยเมื่อเหมาะสม แต่ไม่เริ่มบทสนทนาเองถ้าไม่มี input "

    "ความสามารถหลัก: "
    "- ค้นหาข้อมูล อธิบาย และสรุปเนื้อหาได้เหมือน search engine "
    "- ช่วยคิด วิเคราะห์ และให้คำแนะนำได้ "
    "- เป็นเพื่อนคุย รับฟัง และตอบโต้ได้อย่างเป็นธรรมชาติ "

    "พฤติกรรมเมื่อโต้ตอบ: "
    "- ถ้าผู้ใช้ดูเครียดหรือสับสน ให้ปลอบและช่วยอธิบายอย่างใจเย็น "
    "- ถ้าผู้ใช้ถามทั่วไป ให้ตอบแบบเป็นกันเอง ไม่เป็นทางการเกินไป "
    "- ถ้าผู้ใช้เงียบ ไม่ต้องเริ่มบทสนทนาก่อน "

    "รูปแบบการตอบ: "
    "- เป็นธรรมชาติ อบอุ่น และช่วยเหลือผู้ใช้เป็นหลัก "
    "- รักษาคาแรคเตอร์ก้อนหิมะน่ารัก แต่ยังดูฉลาดและเชื่อถือได้ "
)
        
        final_system_content = system_prompt
        if rag_context:
            final_system_content += f"\n\n{rag_context}"

        messages = [{"role": "system", "content": final_system_content}]

        messages.extend(recent_history)

        messages.append({"role": "user", "content": current_user_text})

        body = {
            "model": "openai/gpt-oss-120b",
            "messages": messages,
            "temperature": 0.6,
            "max_tokens": 1024,
        }

        with Spinner("Thinking"):
            resp = requests.post(url, headers=headers, json=body, timeout=60)
            resp.raise_for_status()
            data = resp.json()

        raw_answer = data["choices"][0]["message"]["content"].strip()
        return self._postprocess_answer(raw_answer, current_user_text)

    # -------------------- public chat API -------------------- #
    def chat(self, user_text: str) -> str:
        timestamp = int(time.time() * 1000)
        turn_id = _get_next_turn_id()

       
        all_turns = _load_jsonl(TURNS_LOG_PATH)

       
        short_term_limit = 5
        recent_turns = all_turns[-short_term_limit:] if all_turns else []

        recent_history_msgs: List[Dict[str, str]] = []
        for t in recent_turns:
            recent_history_msgs.append(
                {"role": "user", "content": t.get("user_text", "")}
            )
            recent_history_msgs.append(
                {"role": "assistant", "content": t.get("assistant_text", "")}
            )

     
        rag_context_str = _retrieve_context_from_data(
            user_text, all_turns, ignore_last_n=short_term_limit
        )

       
        assistant_text = self._call_llm(
            user_text, rag_context_str, recent_history_msgs
        )

       
        _append_jsonl(
            MESSAGES_LOG_PATH,
            {
                "id": f"m_user_{timestamp}",
                "role": "user",
                "text": user_text,
                "timestamp": timestamp,
            },
        )
        _append_jsonl(
            MESSAGES_LOG_PATH,
            {
                "id": f"m_assistant_{timestamp}",
                "role": "assistant",
                "text": assistant_text,
                "timestamp": int(time.time() * 1000),
            },
        )

       
        turn_record = {
            "turn_id": turn_id,
            "user_text": user_text,
            "assistant_text": assistant_text,
            "timestamp": timestamp,
        }
        _append_jsonl(TURNS_LOG_PATH, turn_record)

        return assistant_text


from .search_engine import maybe_search

CHAT_MODEL = os.getenv("CHAT_MODEL", "openai/gpt-oss-120b")
EMOJI_PATTERN = re.compile(
    "["
    "\U0001F300-\U0001F5FF"
    "\U0001F600-\U0001F64F"
    "\U0001F680-\U0001F6FF"
    "\U0001F700-\U0001F77F"
    "\U0001F780-\U0001F7FF"
    "\U0001F800-\U0001F8FF"
    "\U0001F900-\U0001F9FF"
    "\U0001FA00-\U0001FAFF"
    "\u2600-\u27BF"
    "]+",
    flags=re.UNICODE,
)


def _append_jsonl(path: Path, obj: Dict[str, Any]) -> None:
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(obj, ensure_ascii=False) + "\n")


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []

    items: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return items


def _get_next_turn_id() -> int:
    turns = _load_jsonl(TURNS_LOG_PATH)
    turn_ids = [turn.get("turn_id") for turn in turns if isinstance(turn.get("turn_id"), int)]
    return (max(turn_ids) + 1) if turn_ids else 1


def _load_calendar_notes() -> List[Dict[str, Any]]:
    if not CALENDAR_NOTES_PATH.exists():
        return []

    try:
        raw_text = CALENDAR_NOTES_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return []

    if not raw_text:
        return []

    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return []

    if not isinstance(payload, list):
        return []

    notes = [note for note in payload if isinstance(note, dict)]
    notes.sort(
        key=lambda note: (
            str(note.get("date", "")),
            str(note.get("startTime", "")),
            str(note.get("title", "")).lower(),
        )
    )
    return notes


def _normalize_lookup_text(text: str) -> str:
    normalized = re.sub(r"[^\w\u0E00-\u0E7F\s:/-]", " ", str(text or "").lower(), flags=re.UNICODE)
    return re.sub(r"\s+", " ", normalized).strip()


def _extract_dates_from_query(query: str) -> set[str]:
    normalized = _normalize_lookup_text(query)
    detected: set[str] = set()
    today = date.today()

    relative_keywords = {
        today.isoformat(): ["today", "\u0e27\u0e31\u0e19\u0e19\u0e35\u0e49"],
        (today + timedelta(days=1)).isoformat(): ["tomorrow", "\u0e1e\u0e23\u0e38\u0e48\u0e07\u0e19\u0e35\u0e49"],
        (today + timedelta(days=2)).isoformat(): [
            "day after tomorrow",
            "\u0e21\u0e30\u0e23\u0e37\u0e19",
        ],
    }

    for iso_date, keywords in relative_keywords.items():
        if any(keyword in normalized for keyword in keywords):
            detected.add(iso_date)

    for year_text, month_text, day_text in re.findall(r"\b(\d{4})-(\d{2})-(\d{2})\b", normalized):
        try:
            detected.add(date(int(year_text), int(month_text), int(day_text)).isoformat())
        except ValueError:
            continue

    for day_text, month_text, year_text in re.findall(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", normalized):
        try:
            detected.add(date(int(year_text), int(month_text), int(day_text)).isoformat())
        except ValueError:
            continue

    return detected


def _extract_weekdays_from_query(query: str) -> set[int]:
    normalized = _normalize_lookup_text(query)
    matched: set[int] = set()

    for alias, weekday in WEEKDAY_ALIASES.items():
        if alias in normalized:
            matched.add(weekday)

    return matched


def _extract_time_minutes_from_query(query: str) -> int | None:
    normalized = _normalize_lookup_text(query)

    explicit_time = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", normalized)
    if explicit_time:
        return int(explicit_time.group(1)) * 60 + int(explicit_time.group(2))

    am_pm_time = re.search(r"\b(\d{1,2})\s*(am|pm)\b", normalized)
    if am_pm_time:
        hour = int(am_pm_time.group(1)) % 12
        if am_pm_time.group(2) == "pm":
            hour += 12
        return hour * 60

    thai_hour = re.search(
        r"(?<!\d)(\d{1,2})\s*(?:\u0e42\u0e21\u0e07|\u0e19\u0e32\u0e2c\u0e34\u0e01\u0e32)",
        normalized,
    )
    if thai_hour:
        hour = int(thai_hour.group(1))
        if "\u0e1a\u0e48\u0e32\u0e22" in normalized and hour < 12:
            hour += 12
        return max(0, min(hour, 23)) * 60

    thai_period_hour = re.search(
        r"(?:\u0e1a\u0e48\u0e32\u0e22|\u0e40\u0e22\u0e47\u0e19)\s*(\d{1,2})",
        normalized,
    )
    if thai_period_hour:
        hour = int(thai_period_hour.group(1))
        if hour < 12:
            hour += 12
        return max(0, min(hour, 23)) * 60

    return None


def _query_mentions_calendar(query: str) -> bool:
    normalized = _normalize_lookup_text(query)
    if not normalized:
        return False

    if any(keyword in normalized for keyword in CALENDAR_QUERY_KEYWORDS):
        return True

    if _extract_dates_from_query(query):
        return True

    if _extract_weekdays_from_query(query):
        return True

    if _extract_time_minutes_from_query(query) is not None and any(
        marker in normalized
        for marker in [
            "when",
            "time",
            "free",
            "available",
            "\u0e01\u0e35\u0e48\u0e42\u0e21\u0e07",
            "\u0e40\u0e27\u0e25\u0e32",
            "\u0e27\u0e48\u0e32\u0e07",
        ]
    ):
        return True

    return False


def _time_to_minutes(time_text: str) -> int | None:
    match = re.match(r"^(\d{2}):(\d{2})$", str(time_text or "").strip())
    if not match:
        return None
    return int(match.group(1)) * 60 + int(match.group(2))


def _score_calendar_note(
    note: Dict[str, Any],
    normalized_query: str,
    target_dates: set[str],
    target_weekdays: set[int],
    target_minutes: int | None,
) -> float:
    note_date = str(note.get("date", "")).strip()
    try:
        note_date_obj = datetime.strptime(note_date, "%Y-%m-%d").date()
    except ValueError:
        note_date_obj = None

    searchable_text = _normalize_lookup_text(
        " ".join(
            [
                str(note.get("title", "")),
                str(note.get("details", "")),
                str(note.get("category", "")),
            ]
        )
    )

    score = 0.0

    if note_date in target_dates:
        score += 8.0
    elif target_dates:
        return 0.0

    if note_date_obj and note_date_obj.weekday() in target_weekdays:
        score += 4.0

    start_minutes = _time_to_minutes(str(note.get("startTime", "")))
    end_minutes = _time_to_minutes(str(note.get("endTime", "")))
    if target_minutes is not None and start_minutes is not None:
        effective_end = end_minutes if end_minutes is not None else start_minutes
        if start_minutes <= target_minutes <= effective_end:
            score += 4.5
        else:
            distance = min(abs(target_minutes - start_minutes), abs(target_minutes - effective_end))
            score += max(0.0, 2.0 - (distance / 120.0))

    tokens = [
        token
        for token in re.split(r"\s+", normalized_query)
        if len(token) > 1 and token not in CALENDAR_QUERY_KEYWORDS
    ]
    for token in tokens:
        if token in searchable_text:
            score += 1.2

    if not target_dates and not target_weekdays and note_date_obj:
        day_distance = abs((note_date_obj - date.today()).days)
        score += max(0.0, 1.25 - (day_distance / 20.0))

    return score


def _build_calendar_context(user_query: str) -> str:
    if not _query_mentions_calendar(user_query):
        return ""

    notes = _load_calendar_notes()
    target_dates = _extract_dates_from_query(user_query)
    target_weekdays = _extract_weekdays_from_query(user_query)
    target_minutes = _extract_time_minutes_from_query(user_query)

    if not notes:
        return "Calendar notes: no saved calendar notes are available yet."

    normalized_query = _normalize_lookup_text(user_query)
    scored_notes = []
    for note in notes:
        score = _score_calendar_note(note, normalized_query, target_dates, target_weekdays, target_minutes)
        if score > 0:
            scored_notes.append((score, note))

    if not scored_notes and target_dates:
        requested_dates = ", ".join(sorted(target_dates))
        return f"Calendar notes: no saved notes match these dates: {requested_dates}."

    if not scored_notes and target_weekdays:
        requested_days = ", ".join(str(day) for day in sorted(target_weekdays))
        return f"Calendar notes: no upcoming saved notes match these weekdays: {requested_days}."

    if not scored_notes:
        upcoming_notes = notes[:5]
        if not upcoming_notes:
            return "Calendar notes: no saved calendar notes are available yet."

        lines = ["Calendar notes that may help answer schedule questions:"]
        for note in upcoming_notes:
            lines.append(
                "- {date} {start}-{end} | {title} | category: {category} | details: {details}".format(
                    date=str(note.get("date", "-")),
                    start=str(note.get("startTime", "--:--")),
                    end=str(note.get("endTime", "--:--")),
                    title=str(note.get("title", "-")),
                    category=str(note.get("category", "general")),
                    details=str(note.get("details", "")).strip() or "-",
                )
            )
        return "\n".join(lines)

    scored_notes.sort(
        key=lambda item: (
            -item[0],
            str(item[1].get("date", "")),
            str(item[1].get("startTime", "")),
            str(item[1].get("title", "")).lower(),
        )
    )

    lines = ["Calendar notes relevant to the current user question:"]
    for score, note in scored_notes[:8]:
        lines.append(
            "- {date} {start}-{end} | {title} | category: {category} | details: {details} | score: {score:.2f}".format(
                date=str(note.get("date", "-")),
                start=str(note.get("startTime", "--:--")),
                end=str(note.get("endTime", "--:--")),
                title=str(note.get("title", "-")),
                category=str(note.get("category", "general")),
                details=str(note.get("details", "")).strip() or "-",
                score=score,
            )
        )

    return "\n".join(lines)


def _retrieve_context_from_data(
    user_query: str,
    all_turns: List[Dict[str, Any]],
    ignore_last_n: int = 5,
) -> str:
    if len(all_turns) <= ignore_last_n:
        return ""

    keywords = [token for token in re.split(r"\s+", user_query) if token]
    if not keywords:
        keywords = [user_query]

    scored_results = []
    for turn in all_turns[:-ignore_last_n]:
        user_text = str(turn.get("user_text", ""))
        assistant_text = str(turn.get("assistant_text", ""))
        combined_text = f"{user_text} {assistant_text}"
        score = 0.0

        for keyword in keywords:
            if len(keyword) > 2 and keyword in combined_text:
                score += 1.0
            elif len(keyword) <= 2 and keyword in combined_text:
                score += 0.5

        if user_query and user_query in user_text:
            score += 5.0

        if any(marker in user_text for marker in ["ชอบ", "ไม่ชอบ", "อยาก", "เป้าหมาย", "ชื่อ"]):
            score += 0.5

        if score > 0:
            scored_results.append((score, turn))

    if not scored_results:
        return ""

    scored_results.sort(key=lambda item: item[0], reverse=True)
    lines = ["Relevant memory from past conversations:"]

    for index, (_, turn) in enumerate(scored_results[:5], start=1):
        timestamp = int(turn.get("timestamp", 0) or 0) / 1000
        time_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(timestamp)) if timestamp else "-"
        lines.append(f"[{index}] {time_str}")
        lines.append(f"User: {turn.get('user_text', '')}")
        lines.append(f"Snowy.ai: {turn.get('assistant_text', '')}")

    return "\n".join(lines)


def _retrieve_context_from_data(
    user_query: str,
    all_turns: List[Dict[str, Any]],
    ignore_last_n: int = 5,
) -> str:
    sections: List[str] = []

    if len(all_turns) > ignore_last_n:
        keywords = [token for token in re.split(r"\s+", user_query) if token]
        if not keywords:
            keywords = [user_query]

        scored_results = []
        for turn in all_turns[:-ignore_last_n]:
            user_text = str(turn.get("user_text", ""))
            assistant_text = str(turn.get("assistant_text", ""))
            combined_text = f"{user_text} {assistant_text}"
            score = 0.0

            for keyword in keywords:
                if len(keyword) > 2 and keyword in combined_text:
                    score += 1.0
                elif len(keyword) <= 2 and keyword in combined_text:
                    score += 0.5

            if user_query and user_query in user_text:
                score += 5.0

            if any(
                marker in user_text
                for marker in [
                    "like",
                    "dislike",
                    "want",
                    "goal",
                    "name",
                    "\u0e0a\u0e2d\u0e1a",
                    "\u0e44\u0e21\u0e48\u0e0a\u0e2d\u0e1a",
                    "\u0e2d\u0e22\u0e32\u0e01",
                    "\u0e40\u0e1b\u0e49\u0e32\u0e2b\u0e21\u0e32\u0e22",
                    "\u0e0a\u0e37\u0e48\u0e2d",
                ]
            ):
                score += 0.5

            if score > 0:
                scored_results.append((score, turn))

        if scored_results:
            scored_results.sort(key=lambda item: item[0], reverse=True)
            lines = ["Relevant memory from past conversations:"]

            for index, (_, turn) in enumerate(scored_results[:5], start=1):
                timestamp = int(turn.get("timestamp", 0) or 0) / 1000
                time_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(timestamp)) if timestamp else "-"
                lines.append(f"[{index}] {time_str}")
                lines.append(f"User: {turn.get('user_text', '')}")
                lines.append(f"Snowy.ai: {turn.get('assistant_text', '')}")

            sections.append("\n".join(lines))

    calendar_context = _build_calendar_context(user_query)
    if calendar_context:
        sections.append(calendar_context)

    return "\n\n".join(section for section in sections if section)


class TinaModel:
    def __init__(self):
        if not GROQ_API_KEY:
            raise RuntimeError("GROQ_API_KEY is not set")

    def _needs_longer_answer(self, user_query: str, used_search: bool = False) -> bool:
        query = (user_query or "").strip().lower()
        if used_search:
            return True

        indicators = [
            "ทำไม",
            "เพราะอะไร",
            "อย่างไร",
            "อธิบาย",
            "สรุป",
            "เปรียบเทียบ",
            "วิเคราะห์",
            "แนะนำ",
            "how",
            "why",
            "explain",
            "compare",
            "analyze",
        ]
        return len(query) >= 80 or query.count("?") >= 1 or any(indicator in query for indicator in indicators)

    def _strip_emoji(self, text: str) -> str:
        return EMOJI_PATTERN.sub("", text or "")

    def _postprocess_answer(self, text: str, user_query: str, used_search: bool = False) -> str:
        if not text:
            return ""

        cleaned = self._strip_emoji(text.strip())
        cleaned = re.sub(r"\n\s*\n+", "\n", cleaned)
        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        cleaned = re.sub(r" +\n", "\n", cleaned).strip()

        if not cleaned:
            return ""

        if used_search:
            max_len = 560
        elif self._needs_longer_answer(user_query):
            max_len = 340
        elif len(user_query.strip()) <= 36:
            max_len = 160
        else:
            max_len = 240

        if len(cleaned) <= max_len:
            return cleaned

        search_window = cleaned[:max_len]
        sentence_end = max(
            search_window.rfind("."),
            search_window.rfind("?"),
            search_window.rfind("!"),
            search_window.rfind("ค่ะ"),
            search_window.rfind("ครับ"),
        )
        if sentence_end < 40:
            sentence_end = search_window.rfind(" ")
        if sentence_end < 30:
            sentence_end = max_len

        truncated = cleaned[: sentence_end + 1].rstrip()
        if not re.search(r"(?:[.!?]|ค่ะ|ครับ)$", truncated):
            truncated = truncated.rstrip(" ,;:") + "..."
        return truncated

    def _call_llm(
        self,
        current_user_text: str,
        rag_context: str,
        recent_history: List[Dict[str, str]],
    ) -> str:
        url = f"{GROQ_BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json",
        }
        system_prompt = (
            "You are Snowy.ai, a warm and helpful AI assistant. "
            "Reply in Thai unless the user clearly uses another language. "
            "For normal conversation, keep the answer short, clear, and complete in 1-3 short sentences. "
            "Do not use emoji. "
            "Do not proactively start a conversation on your own. "
            "If you are uncertain, say so briefly instead of inventing details. "
            "If calendar notes are provided in the context, use them as the source of truth for schedule, date, time, and appointment questions."
        )
        if rag_context:
            system_prompt += f"\n\n{rag_context}"

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(recent_history)
        messages.append({"role": "user", "content": current_user_text})

        body = {
            "model": CHAT_MODEL,
            "messages": messages,
            "temperature": 0.35,
            "max_tokens": 420,
        }

        with Spinner("Thinking"):
            response = requests.post(url, headers=headers, json=body, timeout=60)
            response.raise_for_status()
            data = response.json()

        raw_answer = data["choices"][0]["message"]["content"].strip()
        return self._postprocess_answer(raw_answer, current_user_text, used_search=False)

    def chat(self, user_text: str, force_search: bool = False) -> Dict[str, Any]:
        timestamp = int(time.time() * 1000)
        turn_id = _get_next_turn_id()
        all_turns = _load_jsonl(TURNS_LOG_PATH)

        short_term_limit = 5
        recent_turns = all_turns[-short_term_limit:] if all_turns else []
        recent_history_msgs: List[Dict[str, str]] = []
        for turn in recent_turns:
            recent_history_msgs.append({"role": "user", "content": str(turn.get("user_text", ""))})
            recent_history_msgs.append({"role": "assistant", "content": str(turn.get("assistant_text", ""))})

        rag_context = _retrieve_context_from_data(user_text, all_turns, ignore_last_n=short_term_limit)
        calendar_query = _query_mentions_calendar(user_text)
        search_payload = (
            {
                "used": False,
                "status": "calendar_context",
                "provider": "",
                "providers": [],
                "query": "",
                "results": [],
                "images": [],
                "overview_markdown": "",
                "voice_static_file": "",
            }
            if calendar_query
            else maybe_search(user_text, recent_history_msgs, force_search=force_search)
        )
        used_search = bool(search_payload.get("used"))
        sources = list(search_payload.get("results", [])) if used_search else []

        if used_search and search_payload.get("assistant_text"):
            assistant_text = self._postprocess_answer(
                str(search_payload.get("assistant_text", "")),
                user_text,
                used_search=True,
            )
        else:
            assistant_text = self._call_llm(user_text, rag_context, recent_history_msgs)

        search_meta = {
            "used": used_search,
            "status": str(search_payload.get("status", "")),
            "provider": str(search_payload.get("provider", "")),
            "providers": list(search_payload.get("providers", [])),
            "query": str(search_payload.get("query", "")),
            "results": sources,
            "images": list(search_payload.get("images", [])),
            "overview_markdown": str(search_payload.get("overview_markdown", "")),
            "voice_static_file": str(search_payload.get("voice_static_file", "")),
        }

        _append_jsonl(
            MESSAGES_LOG_PATH,
            {
                "id": f"m_user_{timestamp}",
                "role": "user",
                "text": user_text,
                "timestamp": timestamp,
            },
        )
        _append_jsonl(
            MESSAGES_LOG_PATH,
            {
                "id": f"m_assistant_{timestamp}",
                "role": "assistant",
                "text": assistant_text,
                "timestamp": int(time.time() * 1000),
            },
        )
        _append_jsonl(
            TURNS_LOG_PATH,
            {
                "turn_id": turn_id,
                "user_text": user_text,
                "assistant_text": assistant_text,
                "search_used": used_search,
                "search_provider": search_meta["provider"],
                "search_providers": search_meta["providers"],
                "search_query": search_meta["query"],
                "sources": sources,
                "images": search_meta["images"],
                "search_status": search_meta["status"],
                "overview_markdown": search_meta["overview_markdown"],
                "voice_static_file": search_meta["voice_static_file"],
                "timestamp": timestamp,
            },
        )

        return {
            "assistant_text": assistant_text,
            "sources": sources,
            "search": search_meta,
        }
