import json
import re
import urllib.request


class LanguageIntake:
    """Converts natural-language requests into a structured order draft.

    Uses Ollama when available and deterministic parsing as an offline fallback.
    """

    def __init__(self, ollama_url: str = "http://127.0.0.1:11434") -> None:
        self.ollama_url = ollama_url

    def parse(self, text: str, model: str = "qwen2.5:1.5b") -> dict:
        text = text.strip()
        if not text:
            raise ValueError("Informe o pedido em linguagem natural.")

        parsed = self._parse_with_ollama(text, model)
        if parsed:
            return parsed
        return self._parse_deterministically(text)

    def _parse_deterministically(self, text: str) -> dict:
        item_match = re.search(r"\b(camiseta|camisetas|calça|calcas|tênis|tenis)\b", text, re.I)
        quantity_match = re.search(r"\b(\d+)\b", text)
        neighborhood_match = re.search(r"\b(Centro|Norte|Sul|Outro)\b", text, re.I)

        item = ""
        if item_match:
            item = item_match.group(1).lower()
            item = item.replace("camisetas", "camiseta").replace("calcas", "calça").replace("tenis", "tênis")

        quantity = int(quantity_match.group(1)) if quantity_match else 0
        neighborhood = neighborhood_match.group(1).title() if neighborhood_match else ""
        return {"item": item, "quantity": quantity, "neighborhood": neighborhood}

    def _parse_with_ollama(self, text: str, model: str) -> dict | None:
        prompt = (
            "Extraia os campos do pedido. Responda apenas JSON válido com keys "
            "item, quantity, neighborhood. Use item entre camiseta, calça ou tênis. "
            "Use neighborhood entre Centro, Norte, Sul ou Outro. Use quantity como inteiro. "
            "Use null para campo ausente. Pedido: " + text
        )
        body = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "format": "json",
        }).encode("utf-8")

        request = urllib.request.Request(
            self.ollama_url + "/api/chat",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
            content = payload.get("message", {}).get("content", "")
            parsed = json.loads(content)
            item = str(parsed.get("item") or "").strip().lower()
            neighborhood = str(parsed.get("neighborhood") or "").strip()
            quantity = parsed.get("quantity")
            if item not in {"camiseta", "calça", "tênis"}:
                item = ""
            if neighborhood not in {"Centro", "Norte", "Sul", "Outro"}:
                neighborhood = ""
            if not isinstance(quantity, int) or isinstance(quantity, bool):
                quantity = 0
            return {"item": item, "quantity": quantity, "neighborhood": neighborhood.title()}
        except Exception:
            return None
