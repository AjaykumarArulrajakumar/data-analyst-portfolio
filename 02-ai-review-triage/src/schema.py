"""Structured-output contract every model must meet."""
TOPICS = ["delivery_delay", "wrong_or_missing_item", "product_quality", "seller_service", "praise", "other"]
OUTPUT_SCHEMA = {
    "type": "object",
    "required": ["topic", "sentiment", "urgency", "needs_reply", "confidence", "summary"],
    "additionalProperties": False,
    "properties": {
        "topic": {"enum": TOPICS},
        "sentiment": {"enum": ["negative", "neutral", "positive"]},
        "urgency": {"type": "integer", "minimum": 1, "maximum": 5},
        "needs_reply": {"type": "boolean"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "summary": {"type": "string", "minLength": 1, "maxLength": 200},
    },
}
ROUTES = {
    "delivery_delay": "logistics",
    "wrong_or_missing_item": "fulfilment",
    "product_quality": "seller-quality",
    "seller_service": "seller-ops",
    "praise": "marketing-testimonials",
    "other": "cx-tier1",
}
