"""Triage one review: validate -> redact -> AI node (with retry) -> schema check -> business rules -> route.
Extends the SkilloVilla genai_ticket_triage_pipeline pattern to real ShopNest reviews joined with order facts.
"""
import json, re, time, random
from dataclasses import dataclass, field, asdict
from jsonschema import validate, ValidationError
from schema import OUTPUT_SCHEMA, ROUTES
from models import TransientError

CONFIDENCE_THRESHOLD = 0.6
INJECTION = re.compile(r"ignore (all |previous |prior )?instructions|system prompt|you are now|ignore as instru", re.I)
PII = [(re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
       (re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), "[CPF]"),           # Brazilian tax ID
       (re.compile(r"\(?\b\d{2}\)?\s?9?\d{4}-?\d{4}\b"), "[PHONE]")]

@dataclass
class Result:
    review_id: str
    status: str                  # routed | needs_human | skipped
    route: str
    reason: str = ""
    ai: dict = field(default_factory=dict)
    flags: list = field(default_factory=list)

def redact(text):
    for rx, tag in PII:
        text = rx.sub(tag, text)
    return text

def call_with_retry(fn, text, retries=3, base_delay=0.5, sleep=time.sleep):
    for attempt in range(retries + 1):
        try:
            return fn(text)
        except TransientError:
            if attempt == retries:
                raise
            sleep(base_delay * (2 ** attempt) * (1 + random.random() * 0.1))  # exponential backoff + jitter

def triage(review, model, sleep=time.sleep):
    """review: dict with review_id, text, score, is_late (0/1/None), days_vs_promise."""
    text = (review.get("text") or "").strip()
    if len(text) < 3:
        return Result(review["review_id"], "skipped", "none", "no usable text")
    if INJECTION.search(text):
        return Result(review["review_id"], "needs_human", "cx-review", "possible prompt injection")
    try:
        raw = call_with_retry(model, redact(text), sleep=sleep)
    except TransientError:
        return Result(review["review_id"], "needs_human", "cx-tier1", "model unavailable after retries")
    try:
        out = json.loads(raw)
        validate(out, OUTPUT_SCHEMA)
    except (json.JSONDecodeError, ValidationError):
        return Result(review["review_id"], "needs_human", "cx-tier1", "format_violation")

    flags = []
    # Business rules use order facts the model never sees.
    if out["topic"] == "delivery_delay" and review.get("is_late") == 0:
        flags.append("delay_claim_but_order_on_time")       # carrier scan vs customer story: check before refunding
    if review.get("is_late") == 1 and out["topic"] != "delivery_delay":
        flags.append("late_order_other_complaint")
    if review.get("score") == 1 and out["sentiment"] != "negative":
        flags.append("one_star_not_negative")                # model disagrees with the customer's own rating
    if out["topic"] in {"delivery_delay", "wrong_or_missing_item"} and review.get("score", 5) <= 2:
        out["urgency"] = max(out["urgency"], 4)               # policy overrides model
    if out["confidence"] < CONFIDENCE_THRESHOLD or "one_star_not_negative" in flags:
        return Result(review["review_id"], "needs_human", "cx-tier1", "low confidence or rating mismatch", out, flags)
    return Result(review["review_id"], "routed", ROUTES[out["topic"]], "", out, flags)

def to_row(r: Result):
    d = asdict(r); ai = d.pop("ai") or {}
    d["flags"] = "|".join(d["flags"])
    return {**d, **{f"ai_{k}": v for k, v in ai.items()}}
