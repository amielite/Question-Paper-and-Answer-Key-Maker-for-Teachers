"""Gemini question generation: builds the prompt, calls Gemini, returns clean JSON questions."""
import json
import re
import uuid

from google import genai
from google.genai import types

TYPES = ("mcq", "short", "long")
LEVELS = ("easy", "medium", "hard")
MAX_SOURCE_CHARS = 40_000


def split_counts(total: int, ratios: dict) -> dict:
    """Split `total` across levels by percentage using the largest-remainder method."""
    s = sum(ratios.values()) or 1
    raw = {k: total * v / s for k, v in ratios.items()}
    out = {k: int(v) for k, v in raw.items()}
    left = total - sum(out.values())
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[:left]:
        out[k] += 1
    return out


def build_plan(counts: dict, marks: dict, ratios: dict) -> list:
    """counts/marks keyed by type -> list of {type, difficulty, count, marks} lines."""
    plan = []
    for t in TYPES:
        for lvl, n in split_counts(counts.get(t, 0), ratios).items():
            if n > 0:
                plan.append({"type": t, "difficulty": lvl, "count": n, "marks": marks[t]})
    return plan


SCHEMA_HELP = """Return ONLY a JSON array. Each item must look like:
{"type": "mcq" | "short" | "long",
 "difficulty": "easy" | "medium" | "hard",
 "question": "question text",
 "options": ["option text", "option text", "option text", "option text"],   // mcq only, exactly 4, no A/B/C/D prefixes
 "answer": "A" | "B" | "C" | "D"   // for mcq: the letter of the correct option
           // for short/long: a model answer with key points / marking scheme
}
Rules: questions must be answerable from the study material only, be unambiguous, not repeat each
other, and have exactly one correct option for MCQs. Short = 2-4 sentence answer; long = detailed answer."""


def _client(api_key: str):
    return genai.Client(api_key=api_key)


def _call(api_key: str, model: str, prompt: str) -> list:
    cfg = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.7)
    last_err = None
    for _ in range(2):  # one retry if the model returns bad JSON
        resp = _client(api_key).models.generate_content(model=model, contents=prompt, config=cfg)
        text = (resp.text or "").strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                data = data.get("questions", [])
            if isinstance(data, list) and data:
                return data
        except json.JSONDecodeError as e:
            last_err = e
    raise ValueError(f"Gemini did not return valid JSON ({last_err}). Please try again.")


def _clean(item: dict, qtype=None, marks=None, difficulty=None) -> dict:
    t = qtype or str(item.get("type", "short")).lower()
    t = t if t in TYPES else "short"
    d = difficulty or str(item.get("difficulty", "medium")).lower()
    d = d if d in LEVELS else "medium"
    q = {
        "id": uuid.uuid4().hex[:8],
        "type": t,
        "difficulty": d,
        "marks": int(marks if marks is not None else item.get("marks", 1)),
        "question": str(item.get("question", "")).strip(),
        "options": [],
        "answer": str(item.get("answer", "")).strip(),
    }
    if t == "mcq":
        opts = [re.sub(r"^\(?[A-Da-d][\).:]\s+", "", str(o)).strip() for o in item.get("options", [])][:4]
        while len(opts) < 4:
            opts.append("")
        q["options"] = opts
        ans = q["answer"]
        if ans.upper()[:1] in "ABCD" and len(ans) <= 2:
            q["answer"] = ans.upper()[:1]
        elif ans in opts:  # model gave the option text instead of the letter
            q["answer"] = "ABCD"[opts.index(ans)]
        else:
            q["answer"] = "A"
    return q


def generate_paper(api_key, model, material, plan) -> list:
    lines = "\n".join(
        f"- {p['count']} {p['difficulty']} {p['type'].upper()} question(s), {p['marks']} mark(s) each" for p in plan
    )
    prompt = (
        "You are an expert exam setter. Create an exam paper from the study material below.\n\n"
        f"Generate exactly:\n{lines}\n\n{SCHEMA_HELP}\n\n"
        f"STUDY MATERIAL:\n\"\"\"\n{material[:MAX_SOURCE_CHARS]}\n\"\"\""
    )
    raw = _call(api_key, model, prompt)
    marks_by_type = {p["type"]: p["marks"] for p in plan}
    out = [_clean(i, marks=marks_by_type.get(str(i.get("type", "")).lower())) for i in raw if i.get("question")]
    order = {t: n for n, t in enumerate(TYPES)}
    lvl = {l: n for n, l in enumerate(LEVELS)}
    out.sort(key=lambda q: (order[q["type"]], lvl[q["difficulty"]]))
    return out


def regenerate_question(api_key, model, material, q, existing) -> dict:
    avoid = "\n".join(f"- {e['question']}" for e in existing)
    prompt = (
        f"Write ONE new {q['difficulty']} {q['type'].upper()} exam question worth {q['marks']} mark(s) "
        "from the study material. It must differ from these existing questions:\n"
        f"{avoid}\n\n{SCHEMA_HELP}\n\nSTUDY MATERIAL:\n\"\"\"\n{material[:MAX_SOURCE_CHARS]}\n\"\"\""
    )
    item = _call(api_key, model, prompt)[0]
    return _clean(item, qtype=q["type"], marks=q["marks"], difficulty=q["difficulty"])
