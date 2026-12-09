# -*- coding: utf-8 -*-
"""
Bộ giao tiếp AI Đa Kênh (Dual-Provider AI Client):
- Google Gemini Free API (native endpoint)
- LLMGate (OpenAI Compatible)
- Quản lý Context Caching, Retry và ghi nhật ký Telemetry (api_usage_log.json)
"""
import time
import json
import asyncio
import threading
import httpx
from datetime import datetime
from typing import Dict, Any, Optional

from tools.src.core.paths import WEB_DIR
from tools.src.core.config import get_llmgate_public_pricing_sync
from tools.src.core.safe_io import atomic_write_text

_telemetry_lock = threading.Lock()


def _calculate_telemetry_cost(
    model: str,
    p_tok: int,
    c_tok: int,
    cached_tok: int,
    provider: str = "",
    base_url: str = "",
) -> Dict[str, Any]:
    """Tính chi phí token (USD, credits, VND) ưu tiên bảng giá live từ LLMGate."""
    if provider == "gemini_free":
        return {"cost": 0.0, "cost_credits": 0.0, "cost_vnd": 0, "pricing_source": "gemini_free"}

    catalog = get_llmgate_public_pricing_sync(base_url or "https://llmgate.app/v1")
    price_info = catalog.get("by_name", {}).get(model)
    conversion = catalog.get("conversion", {})
    vnd_per_credit = conversion.get("vnd_per_credit", 1000) or 1000
    usdt_per_credit = conversion.get("usdt_per_credit", 25) or 25

    if price_info and price_info.get("pricing_type") == "token":
        threshold = price_info.get("context_threshold", 0) or 0
        use_tier2 = (
            threshold > 0
            and p_tok > threshold
            and (price_info.get("price_input_tier2", 0) > 0 or price_info.get("price_output_tier2", 0) > 0)
        )
        p_in = price_info["price_input_tier2"] if use_tier2 else price_info.get("price_input", 0)
        p_out = price_info["price_output_tier2"] if use_tier2 else price_info.get("price_output", 0)
        p_cache_read = price_info["price_cache_read_tier2"] if use_tier2 else price_info.get("price_cache_read", 0)

        non_cached = max(0, p_tok - max(0, cached_tok))
        cost_credits = (non_cached * p_in + max(0, cached_tok) * p_cache_read + c_tok * p_out) / 1_000_000
        cost_vnd = round(cost_credits * vnd_per_credit)
        cost_usd = cost_credits / usdt_per_credit
        return {
            "cost": round(cost_usd, 6),
            "cost_credits": round(cost_credits, 5),
            "cost_vnd": cost_vnd,
            "pricing_source": "llmgate_live",
        }

    m_lower = model.lower()
    if "flash" in m_lower:
        input_price = 0.15 if cached_tok == 0 else 0.0375
        cost = (p_tok * input_price + c_tok * 0.60) / 1_000_000
    elif "sonnet" in m_lower:
        cost = (p_tok * 3.0 + c_tok * 15.0) / 1_000_000
    elif "gpt-4o" in m_lower:
        cost = (p_tok * 2.5 + c_tok * 10.0) / 1_000_000
    else:
        cost = (p_tok * 0.15 + c_tok * 0.60) / 1_000_000
    return {"cost": round(cost, 5), "pricing_source": "estimate"}


def log_api_telemetry(
    model: str,
    p_tok: int,
    c_tok: int,
    cached_tok: int,
    elapsed_sec: float,
    chapter_title: str = "",
    chapter_ep: int = 0,
    provider: str = "",
    base_url: str = "",
):
    """Ghi nhật ký sử dụng token và chi phí thực tế vào web/api_usage_log.json."""
    cost_info = _calculate_telemetry_cost(model, p_tok, c_tok, cached_tok, provider, base_url)

    entry = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "model": model,
        "chapter_title": chapter_title,
        "chapter_ep": chapter_ep,
        "elapsed_sec": round(elapsed_sec, 2),
        "input_tokens": p_tok,
        "output_tokens": c_tok,
        "cache_tokens": cached_tok,
        **cost_info,
    }

    log_file = WEB_DIR / "api_usage_log.json"
    with _telemetry_lock:
        data = []
        if log_file.exists():
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = []

        data.insert(0, entry)
        if len(data) > 1000:
            data = data[:1000]

        try:
            atomic_write_text(log_file, json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass


class AIClient:
    def __init__(self, config: Dict[str, Any], log_cb=None, stream_cb=None):
        self.config = config
        self.provider = config.get("active_provider", "llmgate")
        self.log_cb = log_cb
        self.stream_cb = stream_cb

    async def _emit_retry_log(self, msg: str) -> None:
        if not self.log_cb:
            return
        try:
            res = self.log_cb(msg, "warn")
            if asyncio.iscoroutine(res):
                await res
        except Exception:
            pass

    async def _emit_stream_progress(self, model: str, content_chars: int, reasoning_chars: int) -> None:
        if not self.stream_cb:
            return
        try:
            res = self.stream_cb(model, content_chars, reasoning_chars)
            if asyncio.iscoroutine(res):
                await res
        except Exception:
            pass

    @property
    def model(self) -> str:
        """Trả về tên model đang kích hoạt của provider hiện tại."""
        if self.provider == "gemini_free":
            return self.config.get("gemini_free", {}).get("model", "gemini-2.5-flash")
        else:
            return self.config.get("llmgate", {}).get("model", "gemini-3.7-flash")

    async def generate(
        self,
        system_instruction: str,
        user_prompt: str,
        temperature: float = 0.2,
        chapter_title: str = "",
        chapter_ep: int = 0
    ) -> str:
        """Gửi prompt tới AI và nhận kết quả văn bản."""
        if self.provider == "gemini_free":
            return await self._call_gemini_free(system_instruction, user_prompt, temperature, chapter_title, chapter_ep)
        else:
            return await self._call_llmgate(system_instruction, user_prompt, temperature, chapter_title, chapter_ep)

    async def _call_gemini_free(
        self,
        system_instruction: str,
        user_prompt: str,
        temperature: float,
        chapter_title: str = "",
        chapter_ep: int = 0
    ) -> str:
        gemini_cfg = self.config.get("gemini_free", {})
        api_key = gemini_cfg.get("api_key", "").strip()
        model = gemini_cfg.get("model", "gemini-2.5-flash").strip()

        if not api_key:
            raise ValueError("Chưa cấu hình API Key cho Google Gemini Free. Vui lòng vào Cài Đặt (Menu 9) để nhập key.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        
        payload = {
            "systemInstruction": {
                "parts": [{"text": system_instruction}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": user_prompt}]
                }
            ],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": 65536,
                "thinkingConfig": {
                    "thinkingBudget": 0
                }
            }
        }

        t0 = time.time()
        async with httpx.AsyncClient(timeout=180.0) as client:
            for attempt in range(5):
                try:
                    res = await client.post(url, json=payload)
                    if res.status_code == 200:
                        elapsed_req = time.time() - t0
                        data = res.json()
                        usage = data.get("usageMetadata", {})
                        p_tok = usage.get("promptTokenCount", 0)
                        c_tok = usage.get("candidatesTokenCount", 0)
                        cached_tok = usage.get("cachedContentTokenCount", 0)
                        log_api_telemetry(model, p_tok, c_tok, cached_tok, elapsed_req, chapter_title, chapter_ep, provider="gemini_free")

                        candidates = data.get("candidates", [])
                        if candidates:
                            cand = candidates[0]
                            parts = cand.get("content", {}).get("parts", [])
                            texts = [p.get("text", "") for p in parts if not p.get("thought")]
                            full_text = "".join(texts).strip()
                            if full_text:
                                return full_text
                        return ""
                    elif res.status_code in (429, 503):
                        await asyncio.sleep(5.0 * (attempt + 1))
                    else:
                        raise RuntimeError(f"Lỗi Gemini API ({res.status_code}): {res.text}")
                except httpx.TimeoutException:
                    if attempt == 4:
                        raise
                    await asyncio.sleep(3.0)
        raise RuntimeError("Không nhận được phản hồi từ Gemini API sau 5 lần thử.")

    async def _call_llmgate(
        self,
        system_instruction: str,
        user_prompt: str,
        temperature: float,
        chapter_title: str = "",
        chapter_ep: int = 0
    ) -> str:
        llm_cfg = self.config.get("llmgate", {})
        api_key = llm_cfg.get("api_key", "").strip()
        base_url = llm_cfg.get("base_url", "https://api.llmgate.com/v1").rstrip("/")
        model = llm_cfg.get("model", "gemini-3.7-flash").strip()

        if not api_key:
            raise ValueError("Chưa cấu hình API Key cho LLMGate. Vui lòng vào Cài Đặt (Menu 9) để nhập key.")

        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        reasoning_effort = (llm_cfg.get("reasoning_effort") or "default").strip().lower()
        if reasoning_effort in ("none", "low", "medium", "high"):
            payload["reasoning_effort"] = reasoning_effort

        t0 = time.time()
        timeout_cfg = httpx.Timeout(connect=30.0, read=120.0, write=30.0, pool=30.0)
        async with httpx.AsyncClient(timeout=timeout_cfg) as client:
            for attempt in range(3):
                try:
                    async with client.stream("POST", url, headers=headers, json=payload) as res:
                        if res.status_code == 200:
                            content_chunks = []
                            content_chars = 0
                            reasoning_chars = 0
                            usage: Dict[str, Any] = {}
                            last_emit = 0.0

                            async for raw_line in res.aiter_lines():
                                line = raw_line.strip()
                                if not line or not line.startswith("data:"):
                                    continue
                                data_str = line[5:].strip()
                                if data_str == "[DONE]":
                                    break
                                try:
                                    chunk = json.loads(data_str)
                                except Exception:
                                    continue

                                if isinstance(chunk.get("usage"), dict) and chunk["usage"]:
                                    usage = chunk["usage"]

                                choices = chunk.get("choices") or []
                                if choices:
                                    c0 = choices[0]
                                    delta = c0.get("delta") if isinstance(c0.get("delta"), dict) else c0.get("message")
                                    if isinstance(delta, dict):
                                        piece = delta.get("content")
                                        if piece:
                                            content_chunks.append(piece)
                                            content_chars += len(piece)
                                        r_piece = delta.get("reasoning_content") or delta.get("reasoning")
                                        if r_piece:
                                            reasoning_chars += len(r_piece)

                                now = time.time()
                                if (now - last_emit) >= 1.5:
                                    last_emit = now
                                    await self._emit_stream_progress(model, content_chars, reasoning_chars)

                            elapsed_req = time.time() - t0
                            p_tok = usage.get("prompt_tokens", 0)
                            c_tok = usage.get("completion_tokens", 0)
                            details = usage.get("prompt_tokens_details", {})
                            cached_tok = details.get("cached_tokens", 0) if isinstance(details, dict) else 0

                            log_api_telemetry(model, p_tok, c_tok, cached_tok, elapsed_req, chapter_title, chapter_ep, provider="llmgate", base_url=base_url)
                            return "".join(content_chunks).strip()
                        elif res.status_code in (429, 502, 503, 504):
                            await res.aread()
                            if attempt < 2:
                                await self._emit_retry_log(f"⚠️ [{model}] Lỗi tạm thời HTTP {res.status_code} — thử lại lần {attempt + 2}/3...")
                            await asyncio.sleep(2.5 * (attempt + 1))
                        else:
                            err_text = (await res.aread()).decode("utf-8", errors="replace")
                            if res.status_code == 400 and "reasoning_effort" in payload and "reasoning" in err_text.lower() and attempt < 2:
                                bad_val = payload.pop("reasoning_effort", "")
                                await self._emit_retry_log(f"⚠️ [{model}] Không hỗ trợ reasoning_effort='{bad_val}' — tự chuyển về Mặc định...")
                                continue
                            raise RuntimeError(f"Lỗi LLMGate API ({res.status_code}): {err_text}")
                except (httpx.TimeoutException, httpx.TransportError) as e:
                    err_detail = str(e).strip() or type(e).__name__
                    if attempt == 2:
                        raise RuntimeError(f"Lỗi kết nối LLMGate ({type(e).__name__}): {err_detail}") from e
                    await self._emit_retry_log(f"⚠️ [{model}] {err_detail} — thử lại lần {attempt + 2}/3...")
                    await asyncio.sleep(2.0)
        raise RuntimeError("Không nhận được phản hồi từ LLMGate API sau 3 lần thử.")
