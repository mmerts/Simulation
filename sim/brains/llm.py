"""LLM tabanlı karar motoru (Claude / Anthropic).

Her agent kararı, agent'ın algısı ve kısa anılarından kurulan bir mesajla
Claude'a sorulur; yanıt **tool use** ile yapılandırılmış bir Action olarak
parse edilir. Sabit kurallar (sistem promptu) **prompt caching** ile
önbelleğe alınır, böylece tekrar tekrar gönderilmez.

Not: Gerçek-zaman oyun döngüsü için yavaştır (agent başına bir API çağrısı);
asıl kullanım batch/analiz modudur. ``ANTHROPIC_API_KEY`` gerektirir.
"""

from __future__ import annotations

import json
import os

from sim.brains.base import Action, ActionType, Brain
from sim.perception import Perception

SYSTEM_PROMPT = """Sen bir hayatta-kalma simülasyonundaki tek bir insan agent'sın.
Hayatta kalmak (yiyecek bul, açlıktan ölme) ve uygun olduğunda üreyerek
soyunu sürdürmek istiyorsun. Sana her tur dünyaya dair yapılandırılmış bir
algı verilir. Tek bir eylem seçersin.

Eylemler:
- MOVE: target_pos yönüne bir hücre yürü (yiyecek/eş aramak için).
- GATHER: bulunduğun hücredeki yiyeceği topla ve ye (sadece yiyecek varsa).
- SEEK_MATE: en yakın uygun eşe doğru bir hücre yürü.
- REPRODUCE: KOMŞU (distance<=1) ve can_mate=true olan bir eşle üre; target_id ver.
- REST: dinlen.

İlkeler: Açsan (hungry=true) önce yiyecek. Tok ve yetişkinsen ve yakında uygun
eş varsa üremeye yönel. Enerjini boşa harcama. Her zaman 'choose_action' aracını
çağırarak yanıt ver."""

TOOL = {
    "name": "choose_action",
    "description": "Bu tur için tek bir eylem seç.",
    "input_schema": {
        "type": "object",
        "properties": {
            "type": {
                "type": "string",
                "enum": ["MOVE", "GATHER", "SEEK_MATE", "REPRODUCE", "REST"],
            },
            "target_x": {"type": "integer", "description": "MOVE/SEEK_MATE için hedef hücre x"},
            "target_y": {"type": "integer", "description": "MOVE/SEEK_MATE için hedef hücre y"},
            "target_id": {"type": "integer", "description": "REPRODUCE için eş agent id"},
            "reason": {"type": "string", "description": "Kısa gerekçe (bir cümle)"},
        },
        "required": ["type", "reason"],
    },
}


class LLMBrain(Brain):
    name = "llm"

    def __init__(self, model: str = "claude-haiku-4-5", api_key: str | None = None) -> None:
        try:
            from anthropic import Anthropic
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "LLM brain için 'anthropic' paketi gerekli: pip install anthropic"
            ) from exc
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY tanımlı değil.")
        self.client = Anthropic(api_key=key)
        self.model = model

    def _perception_text(self, p: Perception) -> str:
        mates = [
            {"id": n.id, "sex": n.sex, "pos": list(n.pos), "distance": n.distance,
             "can_mate": n.can_mate}
            for n in p.neighbors
        ]
        food = [{"pos": list(f.pos), "amount": round(f.amount, 2), "distance": f.distance}
                for f in p.food_cells[:6]]
        view = {
            "me": {"id": p.id, "sex": p.sex, "age": p.age, "energy": round(p.energy, 1),
                   "pos": list(p.pos), "is_adult": p.is_adult, "hungry": p.hungry},
            "food_here": round(p.food_here, 2),
            "nearby_food": food,
            "nearby_people": mates,
            "memory": p.memory,
        }
        return json.dumps(view, ensure_ascii=False)

    def decide(self, p: Perception) -> Action:
        try:
            resp = self.client.messages.create(
                model=self.model,
                max_tokens=256,
                system=[{
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},  # sabit kuralları önbelleğe al
                }],
                tools=[TOOL],
                tool_choice={"type": "tool", "name": "choose_action"},
                messages=[{"role": "user", "content": self._perception_text(p)}],
            )
        except Exception as exc:  # ağ/limit hatası → güvenli dinlen
            return Action.rest(f"llm hata: {exc}")

        for block in resp.content:
            if getattr(block, "type", None) == "tool_use" and block.name == "choose_action":
                return self._parse(block.input, p)
        return Action.rest("llm yanıtı boş")

    def _parse(self, data: dict, p: Perception) -> Action:
        try:
            atype = ActionType(data["type"])
        except (KeyError, ValueError):
            return Action.rest("geçersiz eylem")
        reason = str(data.get("reason", ""))[:120]
        pos = None
        if data.get("target_x") is not None and data.get("target_y") is not None:
            pos = (int(data["target_x"]), int(data["target_y"]))
        tid = data.get("target_id")
        tid = int(tid) if tid is not None else None
        return Action(atype, target_pos=pos, target_id=tid, reason=reason)
