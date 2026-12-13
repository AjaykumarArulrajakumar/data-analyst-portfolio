"""Pluggable classifiers. Each is a callable: text -> JSON string (exactly like a real LLM reply).

RuleBaseline   runs offline (Portuguese keyword rules); the benchmark the LLM has to beat.
ClaudeModel    real LLM call via the Anthropic API; needs ANTHROPIC_API_KEY and `pip install anthropic`.
"""
import json, os, re, unicodedata
from pathlib import Path

class TransientError(Exception):
    """Rate limit or timeout: safe to retry."""

def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()

class RuleBaseline:
    name = "rule_baseline"
    RULES = [  # checked in order; first match wins
        ("wrong_or_missing_item", r"errad|falt(ou|ando|a um|a o)|veio outr|diferente do|incomplet|so veio|apenas (um|uma|1)|nao veio|veio so|trocad"),
        ("delivery_delay", r"nao (recebi|chegou|foi entregue|entregue)|ainda nao|atras|demor|fora do prazo|nao recebemos|aguardando|cade|prazo (de entrega )?(venc|expir|passou)"),
        ("product_quality", r"defeit|quebrad|qualidade (ruim|pessima|baixa)|nao funciona|parou de funcionar|estragad|rasgad|danificad|frageis?|vazand"),
        ("seller_service", r"atendimento|vendedor|loja nao|resposta|contato|reembols|devolu|cancel|estorno|nota fiscal"),
        ("praise", r"otim|excelente|recomendo|perfeit|adorei|amei|parabens|antes do prazo|rapid|nota 10|muito bom|tudo certo|bom produto|satisfeit|chegou (bem )?antes|gostei|super"),
    ]
    NEG = r"pessim|horrivel|ruim|nao (recebi|chegou|funciona|recomendo|gostei)|decepcion|absurd|lament|insatisfeit|problema|defeit|errad|falt|nunca mais|engan|demor|atras"
    POS = r"otim|excelente|recomendo|perfeit|adorei|amei|parabens|antes do prazo|rapid|nota 10|muito bom|bom|satisfeit|gostei|tudo certo|super|lind"

    def __call__(self, text):
        t = strip_accents(text)
        topic = next((k for k, p in self.RULES if re.search(p, t)), "other")
        neg, pos = bool(re.search(self.NEG, t)), bool(re.search(self.POS, t))
        sentiment = "negative" if neg and not (pos and topic == "praise") else "positive" if pos else "neutral"
        if topic == "praise" and neg:
            topic = "other"
        urgency = {"delivery_delay": 4, "wrong_or_missing_item": 4, "product_quality": 3, "seller_service": 3}.get(topic, 1)
        if sentiment == "negative" and urgency < 3:
            urgency = 2
        return json.dumps({
            "topic": topic, "sentiment": sentiment, "urgency": urgency,
            "needs_reply": topic in {"delivery_delay", "wrong_or_missing_item", "seller_service"} and sentiment != "positive",
            "confidence": 0.8 if topic != "other" else 0.4,
            "summary": (text.strip().replace("\n", " ")[:157] or "-"),
        })

class ClaudeModel:
    """Real LLM node. Model id from CLAUDE_MODEL (default claude-haiku-5-5)."""
    name = "claude"

    def __init__(self, model=None):
        import anthropic  # imported here so the offline baseline never needs it
        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.model = model or os.environ.get("CLAUDE_MODEL", "claude-haiku-5-5")
        self.system = (Path(__file__).resolve().parent.parent / "config" / "prompt.md").read_text(encoding="utf8")
        self._anthropic = anthropic

    def __call__(self, text):
        try:
            msg = self.client.messages.create(
                model=self.model, max_tokens=300, temperature=0, system=self.system,
                messages=[{"role": "user", "content": f"<review>\n{text}\n</review>"}])
        except (self._anthropic.RateLimitError, self._anthropic.APITimeoutError, self._anthropic.APIConnectionError) as e:
            raise TransientError(str(e))
        out = msg.content[0].text.strip()
        m = re.search(r"\{.*\}", out, re.S)  # tolerate text around the JSON; the schema check decides
        return m.group(0) if m else out

def get_model(name):
    return {"baseline": RuleBaseline, "claude": ClaudeModel}[name]()
