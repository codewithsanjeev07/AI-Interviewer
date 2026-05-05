from __future__ import annotations

from flask import (
    Flask,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from werkzeug.utils import secure_filename

from collections import Counter
from datetime import datetime
from pathlib import Path
import json
import os
import random
import re
import sqlite3
import time
from typing import Any

try:
    from pypdf import PdfReader  # type: ignore
except Exception:
    PdfReader = None

try:
    from openai import OpenAI  # type: ignore
except Exception:
    OpenAI = None


import whisper
whisper_model = whisper.load_model("base")


app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "interview-coach-dev-secret")

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "interview_platform.db"
UPLOAD_DIR = BASE_DIR / "uploads"
RESUME_DIR = BASE_DIR / "resumes"
UPLOAD_DIR.mkdir(exist_ok=True)
RESUME_DIR.mkdir(exist_ok=True)

app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024

from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# API Key
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Debug (optional but recommended)
if not OPENAI_API_KEY:
    print("❌ OPENAI_API_KEY not found. Check your .env file")
else:
    print("✅ OPENAI_API_KEY loaded successfully")

# Models
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_TRANSCRIPTION_MODEL = os.getenv("OPENAI_TRANSCRIPTION_MODEL", "gpt-4o-mini-transcribe")
OPENAI_TRANSCRIPTION_LANGUAGE = os.getenv("OPENAI_TRANSCRIPTION_LANGUAGE", "en")

ROLE_LIBRARY = {
    "Python Developer": {
        "skills": ["Python", "APIs", "SQL", "Flask", "Testing"],
        "Python": {
            "easy": [
                {
                    "question": "What is the difference between a list and a tuple in Python, and when would you choose one over the other?",
                    "expected_keywords": ["list", "tuple", "mutable", "immutable", "use case"],
                    "hint": "Compare mutability and mention one practical use case.",
                    "follow_up": "Why might a tuple be safer than a list when returning multiple values?",
                },
                {
                    "question": "Explain what a Python dictionary is and why it is useful in backend development.",
                    "expected_keywords": ["dictionary", "key", "value", "lookup", "hash"],
                    "hint": "Think about fast lookups and mapping identifiers to data.",
                    "follow_up": "What happens when you access a key that does not exist?",
                },
                {
                    "question": "What is the difference between == and is in Python?",
                    "expected_keywords": ["value", "identity", "object", "memory", "comparison"],
                    "hint": "One compares value, the other compares object identity.",
                    "follow_up": "Why can using is for string comparison cause bugs?",
                },
            ],
            "medium": [
                {
                    "question": "Explain decorators with a real-world backend use case.",
                    "expected_keywords": ["decorator", "wrapper", "function", "reuse", "wraps"],
                    "hint": "Think about authentication, logging, or retry logic.",
                    "follow_up": "How would you create a decorator that accepts parameters?",
                },
                {
                    "question": "Explain mutable default arguments in Python and how to avoid the bugs they cause.",
                    "expected_keywords": ["mutable default", "function definition time", "None", "list", "dict"],
                    "hint": "Why does the same object persist across calls?",
                    "follow_up": "Why is None the most common safe default?",
                },
                {
                    "question": "How would you structure exception handling in a Python API handler?",
                    "expected_keywords": ["try", "except", "finally", "logging", "specific exceptions"],
                    "hint": "Discuss narrow exception handling and response behavior.",
                    "follow_up": "When is catching Exception too broad?",
                },
            ],
            "hard": [
                {
                    "question": "A Python service is CPU-bound during data transformation. Would you use threads, multiprocessing, asyncio, or a different approach?",
                    "expected_keywords": ["GIL", "CPU-bound", "multiprocessing", "asyncio", "threads"],
                    "hint": "Talk about the GIL and what helps CPU-bound work.",
                    "follow_up": "What operational costs come with multiprocessing in production?",
                },
                {
                    "question": "How would you design a reliable caching strategy for a Python backend that serves stale-sensitive data?",
                    "expected_keywords": ["cache", "TTL", "invalidation", "consistency", "stale"],
                    "hint": "Discuss freshness, invalidation, and fallback behavior.",
                    "follow_up": "How would you detect and fix stale cache entries quickly?",
                },
                {
                    "question": "Explain Python's GIL and the kinds of workloads where threads are still useful.",
                    "expected_keywords": ["GIL", "thread", "CPU-bound", "I/O-bound", "concurrency"],
                    "hint": "Split the answer into CPU-bound vs I/O-bound workloads.",
                    "follow_up": "What changes if the workload is mostly network I/O?",
                },
            ],
        },
        "DSA": {
            "easy": [
                {
                    "question": "Find the maximum value in an array and explain the time and space complexity.",
                    "expected_keywords": ["array", "maximum", "loop", "O(n)", "O(1)"],
                    "hint": "A single pass is enough.",
                    "follow_up": "How should your function behave for an empty array?",
                },
                {
                    "question": "Check whether a string is a palindrome.",
                    "expected_keywords": ["palindrome", "two pointers", "reverse", "string", "comparison"],
                    "hint": "You can use either two pointers or a reversed string.",
                    "follow_up": "How would you ignore punctuation and spaces?",
                },
            ],
            "medium": [
                {
                    "question": "Given an array, return the two indices whose values add up to a target.",
                    "expected_keywords": ["hash map", "target", "complement", "O(n)", "index"],
                    "hint": "Think about storing values you've already seen.",
                    "follow_up": "How do duplicate values affect your solution?",
                },
                {
                    "question": "Explain binary search and the edge cases that usually cause bugs.",
                    "expected_keywords": ["binary search", "sorted", "mid", "low", "high"],
                    "hint": "Discuss bounds, loop conditions, and not-found cases.",
                    "follow_up": "Why does boundary handling matter so much in binary search?",
                },
            ],
            "hard": [
                {
                    "question": "Design a data structure that returns the median of a stream of numbers.",
                    "expected_keywords": ["two heaps", "max heap", "min heap", "rebalance", "median"],
                    "hint": "Think about splitting the lower and upper halves.",
                    "follow_up": "How do duplicates and negative numbers change the design?",
                },
                {
                    "question": "How would you detect a cycle in a directed graph and return one valid cycle path?",
                    "expected_keywords": ["DFS", "visited", "recursion stack", "parent", "cycle"],
                    "hint": "Track both visited nodes and the current traversal path.",
                    "follow_up": "What changes if the graph is too large to fit in memory?",
                },
            ],
        },
        "System Design": {
            "easy": [
                {
                    "question": "Design a simple URL shortener.",
                    "expected_keywords": ["short code", "database", "redirect", "unique", "URL"],
                    "hint": "Focus on mapping long URLs to short codes.",
                    "follow_up": "How would you avoid duplicate short codes?",
                }
            ],
            "medium": [
                {
                    "question": "Design an API rate limiter.",
                    "expected_keywords": ["token bucket", "rate limiter", "Redis", "limit", "window"],
                    "hint": "Explain one algorithm and the backing store.",
                    "follow_up": "What happens when the cache backing your limiter is slow?",
                }
            ],
            "hard": [
                {
                    "question": "Design a scalable notification system for email, SMS, and push delivery.",
                    "expected_keywords": ["queue", "retry", "idempotency", "preferences", "dead letter"],
                    "hint": "Think about reliability, retries, and deduplication.",
                    "follow_up": "How would you prove a user is not sent the same alert twice?",
                }
            ],
        },
        "HR": {
            "easy": [
                {
                    "question": "Tell me about yourself in a way that fits this role.",
                    "expected_keywords": ["background", "skills", "project", "role", "goal"],
                    "hint": "Keep it relevant to the role, not your whole life story.",
                    "follow_up": "Why does this role fit your goals right now?",
                }
            ],
            "medium": [
                {
                    "question": "Tell me about a time you solved a difficult engineering problem.",
                    "expected_keywords": ["problem", "action", "result", "learning", "impact"],
                    "hint": "Use a clear story with measurable impact.",
                    "follow_up": "What would you do differently now?",
                }
            ],
            "hard": [
                {
                    "question": "Tell me about a time you missed a deadline and what changed in your process afterward.",
                    "expected_keywords": ["deadline", "root cause", "communication", "ownership", "prevention"],
                    "hint": "Own the miss, explain the cause, and show the process change.",
                    "follow_up": "Which signal did you miss early on?",
                }
            ],
        },
    },
    "Data Analyst": {
        "skills": ["SQL", "Excel", "Python", "Dashboards", "Statistics"],
        "Python": {
            "easy": [
                {
                    "question": "How would you use Python to clean messy CSV data before analysis?",
                    "expected_keywords": ["pandas", "missing values", "types", "duplicates", "cleaning"],
                    "hint": "Think about cleaning steps before analysis.",
                    "follow_up": "Which data-quality check would you run first and why?",
                }
            ],
            "medium": [
                {
                    "question": "How would you detect outliers in a dataset and decide whether to remove them?",
                    "expected_keywords": ["outliers", "IQR", "z-score", "context", "distribution"],
                    "hint": "Mention both statistical methods and business context.",
                    "follow_up": "When would removing outliers be a mistake?",
                }
            ],
            "hard": [
                {
                    "question": "How would you design a data validation pipeline for recurring reporting datasets?",
                    "expected_keywords": ["validation", "pipeline", "schema", "anomaly", "alerts"],
                    "hint": "Discuss checks, automation, and alerting.",
                    "follow_up": "How would you stop bad upstream data from corrupting executive dashboards?",
                }
            ],
        },
        "DSA": {
            "easy": [
                {
                    "question": "Find the average of a list of numbers and explain edge cases.",
                    "expected_keywords": ["sum", "count", "average", "empty list", "division"],
                    "hint": "Cover empty inputs and numeric types.",
                    "follow_up": "How would you handle null values in the list?",
                }
            ],
            "medium": [
                {
                    "question": "Given sales records, group them by product and return total revenue per product.",
                    "expected_keywords": ["hash map", "grouping", "aggregation", "revenue", "loop"],
                    "hint": "Treat it like a grouping problem.",
                    "follow_up": "How would you sort the result by revenue descending?",
                }
            ],
            "hard": [
                {
                    "question": "Design an algorithm to detect repeated anomalies across multiple time series efficiently.",
                    "expected_keywords": ["time series", "window", "anomaly", "pattern", "complexity"],
                    "hint": "Explain the tradeoff between accuracy and compute cost.",
                    "follow_up": "How would you keep this useful on streaming data?",
                }
            ],
        },
        "System Design": {
            "easy": [
                {
                    "question": "Design a simple reporting dashboard pipeline from raw CSV files to charts.",
                    "expected_keywords": ["ETL", "storage", "transform", "dashboard", "refresh"],
                    "hint": "Walk through ingest, clean, store, visualize.",
                    "follow_up": "How would you prevent stale reports?",
                }
            ],
            "medium": [
                {
                    "question": "Design a metrics platform for a business team that needs daily KPI dashboards.",
                    "expected_keywords": ["warehouse", "ETL", "dashboard", "data quality", "latency"],
                    "hint": "Focus on reliability and consistency of metrics.",
                    "follow_up": "How would you handle a late-arriving data source?",
                }
            ],
            "hard": [
                {
                    "question": "Design a real-time anomaly detection dashboard for operations teams.",
                    "expected_keywords": ["streaming", "alerts", "thresholds", "latency", "visualization"],
                    "hint": "Think about ingestion, thresholds, and actionability.",
                    "follow_up": "How would you avoid alert fatigue?",
                }
            ],
        },
        "HR": {
            "easy": [
                {
                    "question": "Tell me about a report or dashboard you built that helped people make better decisions.",
                    "expected_keywords": ["dashboard", "impact", "stakeholders", "insight", "decision"],
                    "hint": "Explain the business outcome, not just the tooling.",
                    "follow_up": "How did you know the dashboard was actually useful?",
                }
            ],
            "medium": [
                {
                    "question": "Tell me about a time your analysis changed someone’s decision.",
                    "expected_keywords": ["analysis", "stakeholder", "decision", "evidence", "impact"],
                    "hint": "Focus on the change in thinking and the evidence that caused it.",
                    "follow_up": "How did you handle pushback?",
                }
            ],
            "hard": [
                {
                    "question": "Describe a time you had incomplete data but still had to make a recommendation.",
                    "expected_keywords": ["uncertainty", "assumptions", "risk", "recommendation", "communication"],
                    "hint": "Show how you managed uncertainty responsibly.",
                    "follow_up": "How did you communicate confidence levels to stakeholders?",
                }
            ],
        },
    },
}


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_: Any) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db() -> None:
    db = sqlite3.connect(DB_PATH)
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS interview_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            interview_type TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            mode TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active',
            simulation_mode INTEGER NOT NULL DEFAULT 0,
            resume_filename TEXT,
            resume_skills TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS interview_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            question_meta TEXT NOT NULL,
            user_answer TEXT NOT NULL,
            transcript_source TEXT NOT NULL,
            model_answer TEXT NOT NULL,
            strengths TEXT NOT NULL,
            weaknesses TEXT NOT NULL,
            improvements TEXT NOT NULL,
            missing_concepts TEXT NOT NULL,
            incorrect_statements TEXT NOT NULL,
            scores_json TEXT NOT NULL,
            feedback_json TEXT NOT NULL,
            video_url TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES interview_sessions(id)
        );

        CREATE TABLE IF NOT EXISTS question_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            question_meta TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(session_id) REFERENCES interview_sessions(id)
        );
        """
    )
    db.commit()
    db.close()


def now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def normalize_role(role: str) -> str:
    if not role:
        return "Python Developer"
    for candidate in ROLE_LIBRARY:
        if candidate.lower() == role.lower():
            return candidate
    return role.strip()


def get_role_profile(role: str) -> dict[str, Any]:
    normalized = normalize_role(role)
    if normalized in ROLE_LIBRARY:
        return ROLE_LIBRARY[normalized]
    return ROLE_LIBRARY["Python Developer"]


def db_insert(query: str, params: tuple[Any, ...]) -> int:
    db = get_db()
    cursor = db.execute(query, params)
    db.commit()
    return int(cursor.lastrowid)


def db_execute(query: str, params: tuple[Any, ...] = ()) -> None:
    db = get_db()
    db.execute(query, params)
    db.commit()


def db_fetchone(query: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
    return get_db().execute(query, params).fetchone()


def db_fetchall(query: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    return get_db().execute(query, params).fetchall()


def clamp(value, minimum=0, maximum=10):
    return round(max(minimum, min(maximum, value)), 1)


def score_label(value):
    return f"{clamp(value)}/10"


def tokenize(text):
    text = re.sub(r"[`'\"(),.:;!?/\\[\]{}]", " ", text.lower())
    return [word for word in text.split() if word]


def keyword_coverage(answer, keywords):
    answer_lower = answer.lower()
    covered = [keyword for keyword in keywords if keyword.lower() in answer_lower]
    missing = [keyword for keyword in keywords if keyword not in covered]
    score = clamp((len(covered) / len(keywords)) * 10 if keywords else 0)
    return covered, missing, score


def infer_resume_skills(text: str, role: str) -> list[str]:
    haystack = text.lower()
    candidate_skills = [
        "python",
        "flask",
        "django",
        "fastapi",
        "sql",
        "postgresql",
        "mysql",
        "pandas",
        "numpy",
        "excel",
        "power bi",
        "tableau",
        "spark",
        "aws",
        "docker",
        "kubernetes",
        "airflow",
        "machine learning",
        "statistics",
        "api",
        "rest",
        "javascript",
        "react",
        "data analysis",
        "etl",
        "dashboard",
    ]
    found = [skill for skill in candidate_skills if skill in haystack]
    if found:
        return sorted(set(found))
    return get_role_profile(role)["skills"][:4]


def extract_resume_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf" and PdfReader is not None:
        try:
            reader = PdfReader(str(path))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception:
            return ""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def upload_resume(file_storage: Any, role: str) -> tuple[str | None, list[str]]:
    if not file_storage or not file_storage.filename:
        return None, []
    filename = secure_filename(file_storage.filename)
    final_name = f"{Path(filename).stem}_{int(time.time() * 1000)}{Path(filename).suffix or '.pdf'}"
    path = RESUME_DIR / final_name
    file_storage.save(path)
    resume_text = extract_resume_text(path)
    return final_name, infer_resume_skills(resume_text, role)


def get_openai_client():
    return None  
    try:
        return OpenAI(api_key=OPENAI_API_KEY)
    except Exception:
        return None


def llm_chat(prompt: str) -> str | None:
    return None  # Always skip API
    client = get_openai_client()
    if client is None:
        return None
    try:
        response = client.responses.create(
            model=OPENAI_MODEL,
            input=prompt,
        )
        return getattr(response, "output_text", None)
    except Exception:
        return None

def transcribe_uploaded_media(path: Path):
    try:
        result = whisper_model.transcribe(str(path))
        transcript = result.get("text", "").strip()

        if not transcript:
            return None, "No speech detected in audio"

        return transcript, None

    except Exception as e:
        return None, f"Transcription failed: {str(e)}"

    file_size = path.stat().st_size
    max_transcription_bytes = 25 * 1024 * 1024
    if file_size > max_transcription_bytes:
        return None, "Automatic transcription supports files up to 25 MB."

    client = get_openai_client()
    if client is None:
        return None, "Automatic transcription is unavailable because the OpenAI API key is not configured."

    try:
        with path.open("rb") as media_file:
            response = client.audio.transcriptions.create(
                model=OPENAI_TRANSCRIPTION_MODEL,
                file=media_file,
                language=OPENAI_TRANSCRIPTION_LANGUAGE or None,
            )
    except Exception as exc:
        return None, f"Automatic transcription failed: {exc}"

    transcript = (getattr(response, "text", "") or "").strip()
    if not transcript:
        return None, "The uploaded recording did not produce a transcript."
    return transcript, None


def get_question_pool(role: str, interview_type: str, difficulty: str) -> list[dict[str, Any]]:
    profile = get_role_profile(role)
    type_pool = profile.get(interview_type)
    if not type_pool:
        type_pool = ROLE_LIBRARY["Python Developer"].get(interview_type, {})
    return type_pool.get(difficulty, [])


def used_questions_for_session(session_id: int) -> set[str]:
    rows = db_fetchall("SELECT question FROM question_events WHERE session_id = ?", (session_id,))
    return {row["question"] for row in rows}


def create_question_record(session_id: int, question: dict[str, Any]) -> None:
    db_insert(
        "INSERT INTO question_events (session_id, question, question_meta, created_at) VALUES (?, ?, ?, ?)",
        (session_id, question["question"], json.dumps(question), now_iso()),
    )


def fallback_generate_question(
    role: str,
    interview_type: str,
    difficulty: str,
    session_id: int | None = None,
    hint_boost: bool = False,
    resume_skills: list[str] | None = None,
) -> dict[str, Any]:
    pool = get_question_pool(role, interview_type, difficulty)
    if not pool:
        pool = get_question_pool("Python Developer", interview_type, difficulty)
    used = used_questions_for_session(session_id) if session_id else set()
    candidates = [question for question in pool if question["question"] not in used]
    if not candidates:
        candidates = pool[:]
    question = dict(random.choice(candidates))
    if hint_boost:
        question["hint"] = f"Hint: {question.get('hint', 'Use a clear structure and cover the key mechanism.')}"
    return question


def sanitize_question_text(question: dict[str, Any] | None) -> dict[str, Any] | None:
    if not question:
        return question
    cleaned = dict(question)
    legacy_suffix_pattern = re.compile(
        r"\s+Tie your answer back to your resume experience with .*? if relevant\.\s*$",
        re.I,
    )
    cleaned["question"] = legacy_suffix_pattern.sub("", cleaned.get("question", "")).strip()
    return cleaned


def generate_question(
    role: str,
    interview_type: str,
    difficulty: str,
    previous_score: float | None,
    resume_skills: list[str] | None,
    session_id: int | None = None,
) -> dict[str, Any]:
    hint_boost = previous_score is not None and previous_score < 5
    llm_prompt = None
    if resume_skills:
        llm_prompt = (
            "Generate one interview question as JSON with keys question, expected_keywords, hint, follow_up. "
            f"Role: {role}. Interview type: {interview_type}. Difficulty: {difficulty}. "
            f"Resume skills: {', '.join(resume_skills[:8])}. "
            f"Previous score: {previous_score if previous_score is not None else 'none'}."
        )
    llm_text = llm_chat(llm_prompt) if llm_prompt else None
    if llm_text:
        try:
            parsed = json.loads(llm_text)
            if isinstance(parsed, dict) and "question" in parsed:
                return parsed
        except Exception:
            pass
    return fallback_generate_question(
        role,
        interview_type,
        difficulty,
        session_id=session_id,
        hint_boost=hint_boost,
        resume_skills=resume_skills,
    )


def depth_analysis(answer: str, missing: list[str], technical_depth: float) -> str:
    if technical_depth < 4.5:
        return "The answer is shallow and mostly descriptive. It needs mechanism, tradeoffs, and a real example."
    if missing:
        return "The answer shows partial understanding, but key concepts are still missing or underexplained."
    if len(answer.split()) < 70:
        return "The answer is directionally correct, but it is too brief to sound interview-ready."
    return "The answer shows working understanding with decent structure and usable technical depth."


def detect_incorrect_statements(answer: str, question: dict[str, Any]) -> list[str]:
    normalized = answer.lower()
    warnings = []
    if "python" in question["question"].lower() and "gil" in normalized and "network faster" in normalized:
        warnings.append("The GIL is not mainly about network speed; it affects execution of Python bytecode in threads.")
    if "binary search" in question["question"].lower() and "unsorted" in normalized:
        warnings.append("Binary search requires sorted data.")
    if "tuple" in question["question"].lower() and "tuple is mutable" in normalized:
        warnings.append("Tuples are immutable in Python.")
    return warnings


def fallback_model_answer(question: dict[str, Any]) -> str:
    keywords = ", ".join(question.get("expected_keywords", []))
    return (
        f"A strong answer should directly address the question, explain the core mechanism, and cover: {keywords}. "
        "It should include one concrete example, one tradeoff or edge case, and end with the practical engineering decision."
    )


def infer_hesitation(answer: str) -> float:
    lowered = answer.lower()
    hedges = [
        "i think",
        "maybe",
        "kind of",
        "sort of",
        "not sure",
        "probably",
        "i guess",
        "maybe i would",
    ]
    return sum(1 for phrase in hedges if phrase in lowered)


def expected_keyword_weight(question_data: dict[str, Any], covered: list[str]) -> tuple[float, float]:
    keywords = question_data.get("expected_keywords", [])
    if not keywords:
        return 0.0, 0.0
    ratio = len(covered) / len(keywords)
    phrase_bonus = sum(0.35 for keyword in keywords if " " in keyword and keyword in covered)
    return ratio, phrase_bonus


def build_dynamic_model_answer(question_data: dict[str, Any]) -> str:
    question = question_data["question"]
    expected = question_data.get("expected_keywords", [])
    if "difference between a list and a tuple" in question.lower():
        return (
            "A list is an ordered, mutable collection, so I would use it when the data needs to change over time.\n"
            "A tuple is also ordered, but it is immutable, so it is better for fixed values such as coordinates or return values.\n"
            "The practical decision is about mutability: lists for updates, tuples for stable data.\n"
            "Tuples also communicate intent more clearly when the values should not be modified accidentally."
        )
    return (
        f"A stronger answer would explicitly cover: {', '.join(expected[:4])}.\n"
        "Start with a direct claim, explain the mechanism, and give one concrete use case.\n"
        "Then mention one tradeoff, edge case, or practical engineering reason behind the choice.\n"
        "That shape sounds much closer to a real interview answer than a short definition."
    )


def structure_score(answer: str) -> float:
    words = tokenize(answer)
    score = 2.0
    if len(words) >= 35:
        score += 2
    if len(words) >= 80:
        score += 1.5
    if re.search(r"example|for example|in practice|scenario|project", answer, re.I):
        score += 1.5
    if re.search(r"because|first|second|finally|however|therefore", answer, re.I):
        score += 1.5
    if re.search(r"edge|tradeoff|risk|complexity|failure|cost|impact", answer, re.I):
        score += 1.5
    return clamp(score)


def technical_depth_score(answer: str, coverage_score: float) -> float:
    words = tokenize(answer)
    score = coverage_score * 0.55
    score += min(len(words) / 35, 2)
    if re.search(r"because|works|internally|memory|state|runtime|algorithm|protocol", answer, re.I):
        score += 1
    if re.search(r"edge|tradeoff|risk|complexity|failure|cost", answer, re.I):
        score += 1
    if re.search(r"example|code|function|database|queue|api|cache|project", answer, re.I):
        score += 1
    return clamp(score)


def clarity_score(answer: str, structure: float) -> float:
    sentences = [part for part in re.split(r"[.!?]+", answer) if part.strip()]
    words = tokenize(answer)
    average_sentence_length = len(words) / len(sentences) if sentences else 999
    score = structure * 0.7 + 2
    if average_sentence_length > 34:
        score -= 1.2
    if len(answer.strip()) < 100:
        score -= 1.5
    if re.search(r"maybe|kind of|sort of|not sure|i think", answer, re.I):
        score -= 0.8
    return clamp(score)


def communication_score(answer: str, clarity: float) -> float:
    score = clarity
    if not re.search(r"I would|The reason|For example|In practice|My approach", answer, re.I):
        score -= 0.5
    return clamp(score)


def completeness_score(coverage_score: float, answer: str) -> float:
    score = coverage_score
    if len(answer.split()) >= 60:
        score += 1
    if re.search(r"example|tradeoff|edge case|risk", answer, re.I):
        score += 1
    return clamp(score)


def voice_analysis(transcript: str, wpm: float, fillers: int, pauses: float) -> dict[str, Any]:
    fluency = 9.0
    confidence = 8.5
    issues = []
    suggestions = []

    if wpm < 105:
        fluency -= 1.5
        confidence -= 1
        issues.append("Speaking pace is too slow")
        suggestions.append("Aim for roughly 120 to 160 words per minute")
    elif wpm > 180:
        fluency -= 1.5
        confidence -= 0.8
        issues.append("Speaking pace is too fast")
        suggestions.append("Slow down when explaining important points")

    if fillers > 5:
        fluency -= 2
        confidence -= 1.6
        issues.append("Too many filler words")
        suggestions.append("Pause silently instead of using filler words")
    elif fillers > 2:
        fluency -= 0.8
        confidence -= 0.5
        issues.append("Some filler words are weakening the answer")
        suggestions.append("Reduce repeated filler words")

    if pauses > 4:
        fluency -= 1.5
        confidence -= 1.4
        issues.append("Long pauses suggest hesitation")
        suggestions.append("Use a point, reason, example structure")

    if len(transcript.strip()) < 120:
        fluency -= 0.6
        confidence -= 0.8
        issues.append("Answer transcript is too short")
        suggestions.append("Add a concrete example and one tradeoff")

    tone = "Confident"
    if confidence < 5.5:
        tone = "Nervous"
    elif confidence < 7:
        tone = "Mixed"

    return {
        "fluency_score": score_label(fluency),
        "confidence_score": score_label(confidence),
        "tone": tone,
        "issues": issues or ["No major voice issue detected"],
        "suggestions": suggestions or ["Maintain the same pace and finish clearly"],
        "raw_fluency": clamp(fluency),
        "raw_confidence": clamp(confidence),
    }


def evaluate_with_llm(
    question: dict[str, Any],
    answer: str,
    mode: str,
    previous_overall: float | None = None,
) -> dict[str, Any] | None:
    prompt = f"""
Act as a strict, experienced technical interviewer evaluating a candidate's spoken answer.

Your goal is to produce a realistic, non-repetitive, and content-grounded evaluation. Each response must feel unique and directly tied to the candidate's answer.

Question: {question['question']}
Expected keywords: {question.get('expected_keywords', [])}
Mode: {mode}
Candidate Answer: {answer}
Previous Score (if any): {previous_overall if previous_overall is not None else "none"}

Rules:
1. Do not generate generic or repeated feedback.
2. Do not reuse the same score pattern unless the content really deserves it.
3. Every score must be justified by actual content from the answer.
4. Weak answers should receive low scores confidently.
5. If the answer improves over the previous attempt, mention it clearly. If it does not improve, explain why.
6. Penalize missing concepts, vague explanations, no examples, and weak structure.
7. Return JSON only.

Return JSON with these keys exactly:
model_answer,
clarity,
technical_accuracy,
completeness,
communication,
confidence,
strengths,
weaknesses,
improvements,
missing_concepts,
incorrect_statements,
final_feedback,
comparison_feedback

Constraints:
- strengths, weaknesses, improvements, missing_concepts, incorrect_statements must be arrays
- final_feedback must be direct, specific, and grounded in the actual answer
- comparison_feedback must be an empty string if no previous score exists
- model_answer must be 4 to 5 lines max and should sound like a better interview answer, not a textbook paragraph
- scores must be numbers from 0 to 10
"""
    llm_text = llm_chat(prompt)
    if not llm_text:
        return None
    try:
        cleaned = llm_text.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
            cleaned = re.sub(r"\s*```$", "", cleaned)
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        return None
    return None


def evaluate_answer(
    question_data: dict[str, Any],
    answer: str,
    mode: str,
    wpm: float = 135,
    fillers: int = 0,
    pauses: float = 0,
    previous_overall: float | None = None,
) -> dict[str, Any]:
    covered, missing, coverage_score = keyword_coverage(answer, question_data["expected_keywords"])
    voice = voice_analysis(answer, wpm, fillers, pauses)
    incorrect = detect_incorrect_statements(answer, question_data)
    answer_text = answer.strip()
    answer_lines = [part.strip() for part in re.split(r"[.!?]+", answer_text) if part.strip()]
    words = tokenize(answer)

    keyword_ratio, phrase_bonus = expected_keyword_weight(question_data, covered)
    structure = structure_score(answer)
    hedge_count = infer_hesitation(answer)
    example_present = bool(re.search(r"for example|for instance|in practice|example|scenario|project", answer, re.I))
    tradeoff_present = bool(re.search(r"tradeoff|edge case|risk|complexity|cost|however|but", answer, re.I))
    use_case_present = bool(re.search(r"when|use it|i would use|choose|for .* use", answer, re.I))
    syntax_only = bool(re.search(r"square bracket|parentheses|\[\]|\(\)", answer, re.I)) and not use_case_present
    ordered_collection_present = bool(re.search(r"ordered|sequence|collection", answer, re.I))

    clarity = 2.0
    if len(answer_lines) >= 2:
        clarity += 1.5
    if structure >= 6:
        clarity += 1.4
    average_sentence_length = len(words) / len(answer_lines) if answer_lines else 999
    if average_sentence_length < 28:
        clarity += 0.9
    elif average_sentence_length > 40:
        clarity -= 1.0
    if len(words) < 28:
        clarity -= 1.2
    if hedge_count:
        clarity -= min(1.2, hedge_count * 0.4)
    clarity = clamp(clarity)

    technical_depth = 1.5 + (keyword_ratio * 4.7) + phrase_bonus
    if ordered_collection_present:
        technical_depth += 0.7
    if use_case_present:
        technical_depth += 0.7
    if tradeoff_present:
        technical_depth += 0.6
    if syntax_only:
        technical_depth -= 1.0
    if incorrect:
        technical_depth -= min(2.5, 1.1 * len(incorrect))
    if len(words) < 30:
        technical_depth -= 0.8
    technical_depth = clamp(technical_depth)

    completeness = 1.5 + (keyword_ratio * 5.0)
    if example_present:
        completeness += 0.8
    if use_case_present:
        completeness += 1.0
    if tradeoff_present:
        completeness += 0.5
    if len(missing) >= max(2, len(question_data["expected_keywords"]) // 2):
        completeness -= 1.2
    if len(words) < 35:
        completeness -= 1.0
    completeness = clamp(completeness)

    communication = 2.0
    if example_present:
        communication += 1.6
    if use_case_present:
        communication += 1.2
    if len(answer_lines) >= 2:
        communication += 1.0
    if structure >= 6:
        communication += 0.8
    if len(words) < 25:
        communication -= 1.2
    if not use_case_present and "when" in question_data["question"].lower():
        communication -= 0.8
    communication = clamp(communication)

    if mode in ("voice", "video"):
        confidence = voice["raw_confidence"]
        communication = clamp((communication * 0.6) + (voice["raw_fluency"] * 0.4))
    else:
        confidence = 4.8
        if hedge_count == 0:
            confidence += 1.2
        if re.search(r"\bis\b|\bare\b|\bmeans\b|\bi would\b", answer, re.I):
            confidence += 0.8
        if len(words) < 25:
            confidence -= 0.9
        confidence = clamp(confidence)

    overall = clamp(
        clarity * 0.22
        + technical_depth * 0.28
        + completeness * 0.22
        + communication * 0.18
        + confidence * 0.10
    )

    strengths = []
    if covered:
        strengths.append("You did state the central concepts directly: " + ", ".join(covered[:4]))
    if example_present and use_case_present:
        strengths.append("You moved past definition and actually tried to explain when the idea would be used.")
    if tradeoff_present:
        strengths.append("You showed some interviewer-level thinking by mentioning a tradeoff or limitation.")
    if not strengths:
        strengths = ["No strong interview signals yet"]

    weaknesses = []
    if incorrect:
        weaknesses.extend(incorrect[:2])
    if missing:
        weaknesses.append("Missing concepts: " + ", ".join(missing[:5]))
    if not use_case_present and "when" in question_data["question"].lower():
        weaknesses.append("You did not answer the 'when would you choose one over the other' part of the question.")
    if syntax_only:
        weaknesses.append("The answer leans on syntax details like brackets or parentheses instead of explaining the design choice.")
    if len(words) < 35:
        weaknesses.append("This is too short to sound like a complete interview answer.")
    if not example_present:
        weaknesses.append("There is no concrete example to prove you can apply the concept.")

    improvements = []
    if missing:
        improvements.append("Add the missing terms explicitly: " + ", ".join(missing[:4]))
    if not use_case_present:
        improvements.append("Answer the decision part directly by saying when you would choose one option over the other.")
    if not example_present:
        improvements.append("Give one concrete example, such as a task list, coordinates, or a function returning fixed values.")
    if syntax_only:
        improvements.append("Do not stop at syntax. Explain mutability, intent, and practical usage.")
    if ordered_collection_present is False:
        improvements.append("Use more precise wording like 'ordered collection' or 'sequence' instead of vague phrasing.")
    if not tradeoff_present:
        improvements.append("Close with one practical reason the choice matters, such as safety, accidental mutation, or hashability.")
    improvements = improvements[:5]

    model_answer = build_dynamic_model_answer(question_data)

    coach_lines = []
    if answer_lines:
        coach_lines.append(f"You started with '{answer_lines[0]}', but that opening never developed into a full explanation.")
    if not use_case_present:
        coach_lines.append("The question asked when to choose one over the other, and your answer never really addressed that decision.")
    if syntax_only:
        coach_lines.append("Most of the answer is about brackets and parentheses, which is surface-level and not what an interviewer is really testing.")
    if missing:
        coach_lines.append("Key ideas are absent: " + ", ".join(missing[:4]) + ".")
    if incorrect:
        coach_lines.append("There is also wording that weakens trust in the answer: " + "; ".join(incorrect[:2]))
    if len(words) < 35:
        coach_lines.append("Right now this sounds more memorized than understood because it ends before the reasoning begins.")
    final_feedback = " ".join(coach_lines[:4]) if coach_lines else "The answer is serviceable, but it still needs sharper reasoning and a concrete use case."

    comparison_feedback = ""
    llm_result = evaluate_with_llm(question_data, answer, mode, previous_overall)
    if llm_result:
        model_answer = llm_result.get("model_answer") or model_answer
        strengths = llm_result.get("strengths") or strengths
        weaknesses = llm_result.get("weaknesses") or weaknesses
        improvements = llm_result.get("improvements") or improvements
        missing = llm_result.get("missing_concepts") or missing
        incorrect = llm_result.get("incorrect_statements") or incorrect
        final_feedback = llm_result.get("final_feedback") or final_feedback
        comparison_feedback = llm_result.get("comparison_feedback") or ""
        llm_clarity = llm_result.get("clarity")
        llm_accuracy = llm_result.get("technical_accuracy")
        llm_completeness = llm_result.get("completeness")
        llm_communication = llm_result.get("communication")
        llm_confidence = llm_result.get("confidence")
        if isinstance(llm_clarity, (int, float)):
            clarity = clamp(llm_clarity)
        if isinstance(llm_accuracy, (int, float)):
            technical_depth = clamp(llm_accuracy)
        if isinstance(llm_completeness, (int, float)):
            completeness = clamp(llm_completeness)
        if isinstance(llm_communication, (int, float)):
            communication = clamp(llm_communication)
        if isinstance(llm_confidence, (int, float)):
            confidence = clamp(llm_confidence)
        overall = clamp(
            clarity * 0.22
            + technical_depth * 0.28
            + completeness * 0.22
            + communication * 0.18
            + confidence * 0.10
        )

    if previous_overall is not None and not comparison_feedback:
        delta = round(overall - previous_overall, 1)
        if delta >= 0.8:
            comparison_feedback = f"This is better than the previous attempt by {delta} points because the answer carries more actual substance."
        elif delta <= -0.8:
            comparison_feedback = f"This drops {abs(delta)} points from the previous attempt because the explanation is thinner or less precise."
        else:
            comparison_feedback = "The score stayed close to the previous attempt because the same gaps are still present."

    comparison = {
        "matched_points": covered,
        "gaps": missing,
        "incorrect_statements": incorrect,
    }

    return {
        "question": question_data["question"],
        "hint": question_data.get("hint", ""),
        "model_answer": model_answer,
        "comparison": comparison,
        "evaluation": {
            "scores": {
                "clarity": score_label(clarity),
                "technical_depth": score_label(technical_depth),
                "completeness": score_label(completeness),
                "confidence": score_label(confidence),
                "communication": score_label(communication),
                "overall": score_label(overall),
            },
            "strengths": strengths,
            "weaknesses": weaknesses or ["No major content weakness detected"],
            "improvements": improvements,
            "text_answer_analysis": {
                "keyword_coverage": score_label(coverage_score),
                "missing_concepts": missing,
                "incorrect_statements": incorrect,
                "depth_analysis": depth_analysis(answer, missing, technical_depth),
                "structure_score": score_label(structure),
            },
            "voice_analysis": {
                "fluency_score": voice["fluency_score"],
                "confidence_score": voice["confidence_score"],
                "tone": voice["tone"],
                "issues": voice["issues"],
                "suggestions": voice["suggestions"],
            },
            "final_feedback": final_feedback,
            "comparison_feedback": comparison_feedback,
        },
        "follow_up_question": question_data["follow_up"] if overall < 7 or missing else "",
        "next_difficulty": recommend_next_difficulty(overall, session.get("current_difficulty", "medium")),
    }


def recommend_next_difficulty(overall: float, current: str) -> str:
    order = ["easy", "medium", "hard"]
    try:
        index = order.index(current)
    except ValueError:
        index = 1
    if overall >= 7.5:
        index = min(index + 1, len(order) - 1)
    elif overall < 5:
        index = max(index - 1, 0)
    return order[index]


def create_learning_plan(latest_feedback: dict[str, Any] | None, weak_areas: list[str]) -> list[dict[str, str]]:
    if not latest_feedback:
        return [
            {"day": "Day 1", "focus": "Run your first simulated interview and collect a baseline."},
            {"day": "Day 2", "focus": "Review strengths and practice one follow-up answer with structure."},
            {"day": "Day 3", "focus": "Pick your weakest topic and solve 3 focused practice questions."},
        ]

    missing = latest_feedback["evaluation"]["text_answer_analysis"].get("missing_concepts", [])
    plan = [
        {"day": "Day 1", "focus": "Rewrite your last answer using claim, explanation, example, tradeoff."},
        {"day": "Day 2", "focus": "Study: " + (", ".join(missing[:3]) if missing else ", ".join(weak_areas[:3]) or "core fundamentals")},
        {"day": "Day 3", "focus": "Record one timed answer without retries and compare against the model answer."},
        {"day": "Day 4", "focus": "Reduce fillers and pauses by practicing 2-minute structured answers aloud."},
        {"day": "Day 5", "focus": "Attempt one harder follow-up question in your weakest interview area."},
    ]
    return plan


def fetch_session_history(limit: int = 8) -> list[dict[str, Any]]:
    sessions = db_fetchall(
        """
        SELECT id, role, interview_type, difficulty, mode, status, created_at, resume_filename
        FROM interview_sessions
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    results: list[dict[str, Any]] = []
    for row in sessions:
        answer_rows = db_fetchall(
            "SELECT scores_json FROM interview_answers WHERE session_id = ?",
            (row["id"],),
        )
        scores = [float(json.loads(item["scores_json"])["overall"].split("/")[0]) for item in answer_rows]
        results.append(
            {
                "id": row["id"],
                "role": row["role"],
                "interview_type": row["interview_type"],
                "difficulty": row["difficulty"],
                "mode": row["mode"],
                "status": row["status"],
                "created_at": row["created_at"],
                "resume_filename": row["resume_filename"],
                "answer_count": len(answer_rows),
                "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
            }
        )
    return results


def fetch_recent_answers(limit: int = 8) -> list[sqlite3.Row]:
    return db_fetchall(
        """
        SELECT a.*, s.role, s.interview_type, s.mode
        FROM interview_answers a
        JOIN interview_sessions s ON s.id = a.session_id
        ORDER BY a.id DESC
        LIMIT ?
        """,
        (limit,),
    )


def build_dashboard_data() -> dict[str, Any]:
    sessions = fetch_session_history(12)
    answers = fetch_recent_answers(30)

    skill_scores: dict[str, list[float]] = {}
    trend_labels = []
    trend_values = []
    weak_counter: Counter[str] = Counter()

    for row in answers:
        scores = json.loads(row["scores_json"])
        overall = float(scores["overall"].split("/")[0])
        skill = row["interview_type"]
        skill_scores.setdefault(skill, []).append(overall)
        trend_labels.append(f"#{row['id']}")
        trend_values.append(overall)
        feedback = json.loads(row["feedback_json"])
        weak_counter.update(feedback["evaluation"]["text_answer_analysis"].get("missing_concepts", []))

    avg_by_skill = {
        skill: round(sum(values) / len(values), 1) for skill, values in skill_scores.items()
    }
    weak_areas = [item for item, _ in weak_counter.most_common(5)]

    latest_feedback = json.loads(answers[0]["feedback_json"]) if answers else None
    learning_plan = create_learning_plan(latest_feedback, weak_areas)

    return {
        "sessions": sessions,
        "answers": answers,
        "metrics": {
            "total_sessions": len(sessions),
            "completed_answers": len(answers),
            "average_score": round(sum(trend_values) / len(trend_values), 1) if trend_values else 0,
            "weak_areas": weak_areas,
        },
        "charts": {
            "skill_labels": list(avg_by_skill.keys()),
            "skill_values": list(avg_by_skill.values()),
            "trend_labels": trend_labels[-8:],
            "trend_values": trend_values[-8:],
        },
        "learning_plan": learning_plan,
        "latest_feedback": latest_feedback,
    }


def create_session_record(role: str, interview_type: str, difficulty: str, mode: str, simulation_mode: bool, resume_filename: str | None, resume_skills: list[str]) -> int:
    return db_insert(
        """
        INSERT INTO interview_sessions (
            role, interview_type, difficulty, mode, status, simulation_mode,
            resume_filename, resume_skills, created_at, updated_at
        ) VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?, ?)
        """,
        (
            role,
            interview_type,
            difficulty,
            mode,
            1 if simulation_mode else 0,
            resume_filename,
            json.dumps(resume_skills),
            now_iso(),
            now_iso(),
        ),
    )


def current_session_record() -> sqlite3.Row | None:
    session_id = session.get("active_session_id")
    if not session_id:
        return None
    return db_fetchone("SELECT * FROM interview_sessions WHERE id = ?", (session_id,))


def serialize_question(question: dict[str, Any]) -> str:
    return json.dumps(question)


def save_answer_record(
    session_id: int,
    question_data: dict[str, Any],
    answer: str,
    transcript_source: str,
    evaluation: dict[str, Any],
    video_url: str | None,
) -> int:
    return db_insert(
        """
        INSERT INTO interview_answers (
            session_id, question, question_meta, user_answer, transcript_source,
            model_answer, strengths, weaknesses, improvements, missing_concepts,
            incorrect_statements, scores_json, feedback_json, video_url, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            session_id,
            question_data["question"],
            serialize_question(question_data),
            answer,
            transcript_source,
            evaluation["model_answer"],
            json.dumps(evaluation["evaluation"]["strengths"]),
            json.dumps(evaluation["evaluation"]["weaknesses"]),
            json.dumps(evaluation["evaluation"]["improvements"]),
            json.dumps(evaluation["evaluation"]["text_answer_analysis"]["missing_concepts"]),
            json.dumps(evaluation["evaluation"]["text_answer_analysis"]["incorrect_statements"]),
            json.dumps(evaluation["evaluation"]["scores"]),
            json.dumps(evaluation),
            video_url,
            now_iso(),
        ),
    )


def update_session_difficulty(session_id: int, difficulty: str) -> None:
    db_execute(
        "UPDATE interview_sessions SET difficulty = ?, updated_at = ? WHERE id = ?",
        (difficulty, now_iso(), session_id),
    )


@app.route("/", methods=["GET"])
def home() -> str:
    dashboard = build_dashboard_data()
    active = current_session_record()
    current_question = sanitize_question_text(session.get("current_question"))
    evaluation = None
    latest_answer_id = session.get("latest_answer_id")
    if latest_answer_id:
        answer_row = db_fetchone(
            "SELECT feedback_json FROM interview_answers WHERE id = ?",
            (latest_answer_id,),
        )
        if answer_row:
            evaluation = json.loads(answer_row["feedback_json"])
    score_values = None
    if evaluation:
        scores = evaluation["evaluation"]["scores"]
        score_values = {
            key: float(value.split("/")[0])
            for key, value in scores.items()
            if key in {"clarity", "technical_depth", "completeness", "confidence", "communication", "overall"}
        }

    return render_template(
        "index.html",
        role=active["role"] if active else "Python Developer",
        level=session.get("current_level", "intermediate"),
        interview_type=active["interview_type"] if active else "Python",
        mode=active["mode"] if active else "video",
        difficulty=active["difficulty"] if active else "medium",
        current_question=current_question,
        evaluation=evaluation,
        evaluation_json=json.dumps(evaluation, indent=2) if evaluation else "",
        score_values=score_values,
        uploaded_video_url=session.get("uploaded_video_url"),
        types=["Python", "DSA", "System Design", "HR"],
        roles=list(ROLE_LIBRARY.keys()),
        dashboard=dashboard,
        active_session=active,
        simulation_mode=bool(active["simulation_mode"]) if active else False,
        resume_skills=json.loads(active["resume_skills"]) if active and active["resume_skills"] else [],
        current_resume_filename=active["resume_filename"] if active and active["resume_filename"] else "",
        show_resume_guidance=session.get("show_resume_guidance", False),
        answer_text=session.get("current_answer", ""),
        inline_error=session.pop("inline_error", None),
    )


@app.route("/interview/start", methods=["POST"])
def start_interview() -> Any:
    role = normalize_role(request.form.get("role", "Python Developer"))
    level = request.form.get("level", "intermediate")
    interview_type = request.form.get("interview_type", "Python")
    mode = request.form.get("mode", "video")
    simulation_mode = request.form.get("simulation_mode") == "on"
    difficulty = {"beginner": "easy", "intermediate": "medium", "advanced": "hard"}.get(level, "medium")

    resume_filename = None
    resume_skills: list[str] = []
    resume_file = request.files.get("resume")
    if resume_file and resume_file.filename:
        resume_filename, resume_skills = upload_resume(resume_file, role)

    session_id = create_session_record(role, interview_type, difficulty, mode, simulation_mode, resume_filename, resume_skills)
    session["active_session_id"] = session_id
    session["current_level"] = level
    session["current_difficulty"] = difficulty
    session["current_answer"] = ""
    session["uploaded_video_url"] = None
    session["latest_answer_id"] = None
    session["inline_error"] = None
    session["show_resume_guidance"] = bool(resume_skills)

    question = generate_question(role, interview_type, difficulty, None, resume_skills, session_id=session_id)
    session["current_question"] = question
    create_question_record(session_id, question)
    return redirect(url_for("home"))


@app.route("/interview/evaluate", methods=["POST"])
def evaluate_route() -> Any:
    active = current_session_record()
    if active is None:
        return redirect(url_for("home"))

    question = session.get("current_question")
    if not question:
        return redirect(url_for("home"))

    answer = request.form.get("answer", "").strip()
    uploaded_video_url = request.form.get("uploaded_video_url") or session.get("uploaded_video_url")
    transcript_source = "text"
    if active["mode"] == "voice":
        transcript_source = "voice"
    elif active["mode"] == "video":
        transcript_source = "video"

    if not answer:
        if uploaded_video_url:
            session["inline_error"] = "Video uploaded successfully, but no transcript is available yet. Wait for automatic transcription to finish, or type your answer before evaluation."
        else:
            session["inline_error"] = "Provide a transcript or text answer before evaluation."
        session["current_answer"] = answer
        return redirect(url_for("home"))

    session["current_answer"] = answer

    wpm = float(request.form.get("wpm", 135) or 135)
    fillers = int(request.form.get("fillers", 0) or 0)
    pauses = float(request.form.get("pauses", 0) or 0)
    previous_overall = None
    latest_answer_id = session.get("latest_answer_id")
    if latest_answer_id:
        previous_row = db_fetchone("SELECT feedback_json FROM interview_answers WHERE id = ?", (latest_answer_id,))
        if previous_row:
            previous_feedback = json.loads(previous_row["feedback_json"])
            previous_overall = float(previous_feedback["evaluation"]["scores"]["overall"].split("/")[0])

    evaluation = evaluate_answer(question, answer, active["mode"], wpm, fillers, pauses, previous_overall)
    answer_id = save_answer_record(int(active["id"]), question, answer, transcript_source, evaluation, uploaded_video_url)
    update_session_difficulty(int(active["id"]), evaluation["next_difficulty"])
    session["current_difficulty"] = evaluation["next_difficulty"]
    session["latest_answer_id"] = answer_id
    session["uploaded_video_url"] = uploaded_video_url
    session["inline_error"] = None
    return redirect(url_for("home"))


@app.route("/interview/next", methods=["POST"])
def next_question() -> Any:
    active = current_session_record()
    if active is None:
        return redirect(url_for("home"))

    resume_skills = json.loads(active["resume_skills"]) if active["resume_skills"] else []
    latest_answer_id = session.get("latest_answer_id")
    previous_score = None
    if latest_answer_id:
        answer_row = db_fetchone("SELECT feedback_json FROM interview_answers WHERE id = ?", (latest_answer_id,))
        if answer_row:
            latest = json.loads(answer_row["feedback_json"])
            previous_score = float(latest["evaluation"]["scores"]["overall"].split("/")[0])

    difficulty = session.get("current_difficulty", active["difficulty"])
    question = generate_question(active["role"], active["interview_type"], difficulty, previous_score, resume_skills, session_id=int(active["id"]))
    session["current_question"] = question
    session["current_answer"] = ""
    session["uploaded_video_url"] = None
    session["latest_answer_id"] = None
    session["inline_error"] = None
    session["show_resume_guidance"] = False
    create_question_record(int(active["id"]), question)
    return redirect(url_for("home"))


@app.route("/history/<int:session_id>")
def history_detail(session_id: int) -> Any:
    rows = db_fetchall(
        "SELECT * FROM interview_answers WHERE session_id = ? ORDER BY id DESC",
        (session_id,),
    )
    payload = []
    for row in rows:
        payload.append(
            {
                "id": row["id"],
                "question": row["question"],
                "answer": row["user_answer"],
                "feedback": json.loads(row["feedback_json"]),
                "video_url": row["video_url"],
                "created_at": row["created_at"],
            }
        )
    return jsonify(payload)


@app.route("/upload-video", methods=["POST"])
def upload_video():
    if "video" not in request.files:
        return jsonify({"ok": False, "error": "No video file received"}), 400
    video = request.files["video"]
    if not video.filename:
        return jsonify({"ok": False, "error": "Invalid video filename"}), 400

    filename = secure_filename(video.filename)
    suffix = Path(filename).suffix or ".webm"
    final_name = f"{Path(filename).stem}_{int(time.time() * 1000)}{suffix}"
    path = UPLOAD_DIR / final_name
    video.save(path)
    file_url = url_for("uploaded_file", filename=final_name)
    session["uploaded_video_url"] = file_url
    transcript, transcription_error = transcribe_uploaded_media(path)
    if transcript:
        session["current_answer"] = transcript
        session["inline_error"] = None
    return jsonify(
        {
            "ok": True,
            "filename": final_name,
            "url": file_url,
            "transcript": transcript or "",
            "transcribed": bool(transcript),
            "transcription_error": transcription_error or "",
        }
    )


@app.route("/uploads/<path:filename>")
def uploaded_file(filename: str) -> Any:
    return send_from_directory(UPLOAD_DIR, filename)


@app.route("/api/dashboard")
def dashboard_api() -> Any:
    return jsonify(build_dashboard_data())


init_db()

if __name__ == "__main__":
    app.run(debug=True)
