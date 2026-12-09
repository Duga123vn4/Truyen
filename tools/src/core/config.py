# -*- coding: utf-8 -*-
"""
Quản lý cấu hình AI, API Keys và lựa chọn Model tự động:
- Google Gemini Free API
- LLMGate (OpenAI Compatible)
"""
import copy
import json
import time
import threading
import httpx
from urllib.parse import urlparse
from typing import Dict, Any, List, Optional
from rich.console import Console
from rich.prompt import Prompt, Confirm

from tools.src.core.paths import CONFIG_FILE
from tools.src.core.safe_io import atomic_write_text

console = Console()

_LLMGATE_CACHE_LOCK = threading.Lock()
_LLMGATE_CACHE_TTL_SEC = 600.0
_LLMGATE_PUBLIC_CACHE: Dict[str, Any] = {
    "fetched_at": 0.0,
    "origin": "",
    "by_name": {},
    "conversion": {"vnd_per_credit": 1000, "credit_per_vnd": 0.001, "usdt_per_credit": 25},
}

DEFAULT_CONFIG = {
    "active_provider": "llmgate",
    "glossary_mode": "smart_filter",
    "ui_theme": "light",
    "gemini_free": {
        "api_key": "",
        "model": "gemini-2.5-flash"
    },
    "llmgate": {
        "api_key": "",
        "base_url": "https://api.llmgate.com/v1",
        "model": "gemini-3.7-flash",
        "reasoning_effort": "default"
    }
}

def load_config() -> Dict[str, Any]:
    """Tải cấu hình từ ai_config.json."""
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                user_cfg = json.load(f)
                # Cập nhật đệ quy nhẹ
                for k, v in user_cfg.items():
                    if isinstance(v, dict) and k in cfg and isinstance(cfg[k], dict):
                        cfg[k].update(v)
                    else:
                        cfg[k] = v
        except Exception:
            pass
    return cfg

def save_config(cfg: Dict[str, Any]) -> None:
    """Lưu cấu hình vào ai_config.json."""
    atomic_write_text(CONFIG_FILE, json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

def _extract_llmgate_origin(base_url: str) -> Optional[str]:
    """Trả về origin (scheme://host[:port]) nếu base_url trỏ tới llmgate.app, ngược lại trả None."""
    try:
        parsed = urlparse((base_url or "").strip())
        host = (parsed.hostname or "").lower()
        if host == "llmgate.app" or host.endswith(".llmgate.app"):
            scheme = parsed.scheme or "https"
            netloc = parsed.netloc
            return f"{scheme}://{netloc}"
    except Exception:
        pass
    return None


def _build_llmgate_pricing_map(models_payload: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Chuẩn hóa danh sách model từ /api/v1/public/models thành dict theo model_name & aliases."""
    inner = models_payload.get("data") if isinstance(models_payload.get("data"), dict) else models_payload
    by_name: Dict[str, Dict[str, Any]] = {}
    for m in inner.get("models", []):
        name = (m.get("model_name") or "").strip()
        if not name:
            continue
        spec = m.get("spec") if isinstance(m.get("spec"), dict) else {}
        mult = float(m.get("price_multiplier", 1) or 1)
        def _eff(val):
            return round(float(val or 0) * mult, 6)
        info = {
            "display_name": m.get("display_name") or name,
            "description": m.get("description") or "",
            "pricing_type": m.get("pricing_type") or "token",
            "price_input": _eff(m.get("price_input", 0)),
            "price_output": _eff(m.get("price_output", 0)),
            "price_cache_read": _eff(m.get("price_cache_read", 0)),
            "price_cache_write": _eff(m.get("price_cache_write", 0)),
            "context_threshold": m.get("context_threshold", 0) or 0,
            "price_input_tier2": _eff(m.get("price_input_tier2", 0)),
            "price_output_tier2": _eff(m.get("price_output_tier2", 0)),
            "price_cache_read_tier2": _eff(m.get("price_cache_read_tier2", 0)),
            "price_cache_write_tier2": _eff(m.get("price_cache_write_tier2", 0)),
            "price_multiplier": mult,
            "owned_by": spec.get("owned_by", ""),
            "context_length": spec.get("context_length", 0) or 0,
            "max_completion_tokens": spec.get("max_completion_tokens", 0) or 0,
            "official": m.get("official") if isinstance(m.get("official"), dict) else {},
        }
        by_name[name] = info
        for alias in (m.get("aliases") or []):
            if isinstance(alias, str) and alias.strip() and alias not in by_name:
                by_name[alias.strip()] = info
    return by_name


def _sort_llmgate_models(models: List[str]) -> List[str]:
    """Ưu tiên các model phổ biến lên đầu danh sách."""
    def sort_key(name: str):
        n = name.lower()
        if "gemini-3.8" in n or "gemini-4" in n: return 1
        if "gemini-3.7" in n: return 2
        if "gemini-3.6" in n: return 3
        if "gemini-3.5" in n: return 4
        if "gemini-3" in n: return 5
        if "gemini-2.5" in n: return 6
        if "claude-sonnet-5" in n or "claude-opus-5" in n: return 7
        if "claude-sonnet-4" in n or "claude-opus-4" in n: return 8
        if "claude" in n: return 9
        if "gpt-6" in n or "gpt-5" in n or "gpt-4o" in n: return 10
        if "deepseek" in n: return 11
        return 20
    models.sort(key=sort_key)
    return models


async def fetch_llmgate_public_pricing(base_url: str = "https://llmgate.app/v1", force_refresh: bool = False) -> Dict[str, Any]:
    """Lấy bảng giá và tỷ giá quy đổi công khai từ LLMGate (có cache 10 phút)."""
    origin = _extract_llmgate_origin(base_url)
    if not origin:
        return {"by_name": {}, "conversion": dict(_LLMGATE_PUBLIC_CACHE["conversion"])}

    now = time.time()
    with _LLMGATE_CACHE_LOCK:
        if (
            not force_refresh
            and _LLMGATE_PUBLIC_CACHE["origin"] == origin
            and (now - _LLMGATE_PUBLIC_CACHE["fetched_at"]) < _LLMGATE_CACHE_TTL_SEC
            and _LLMGATE_PUBLIC_CACHE["by_name"]
        ):
            return {
                "by_name": _LLMGATE_PUBLIC_CACHE["by_name"],
                "conversion": _LLMGATE_PUBLIC_CACHE["conversion"],
            }

    by_name: Dict[str, Dict[str, Any]] = {}
    conversion = dict(_LLMGATE_PUBLIC_CACHE["conversion"])
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res_models = await client.get(f"{origin}/api/v1/public/models")
            if res_models.status_code == 200:
                by_name = _build_llmgate_pricing_map(res_models.json())
            res_pricing = await client.get(f"{origin}/api/v1/public/pricing")
            if res_pricing.status_code == 200:
                p_json = res_pricing.json()
                p_inner = p_json.get("data") if isinstance(p_json.get("data"), dict) else p_json
                conv = p_inner.get("conversion")
                if isinstance(conv, dict) and conv.get("vnd_per_credit"):
                    conversion = conv
        if by_name:
            with _LLMGATE_CACHE_LOCK:
                _LLMGATE_PUBLIC_CACHE["fetched_at"] = time.time()
                _LLMGATE_PUBLIC_CACHE["origin"] = origin
                _LLMGATE_PUBLIC_CACHE["by_name"] = by_name
                _LLMGATE_PUBLIC_CACHE["conversion"] = conversion
    except Exception:
        pass
    return {"by_name": by_name, "conversion": conversion}


def get_llmgate_public_pricing_sync(base_url: str = "https://llmgate.app/v1") -> Dict[str, Any]:
    """Phiên bản đồng bộ (có cache 10 phút) dùng cho log_api_telemetry."""
    origin = _extract_llmgate_origin(base_url)
    if not origin:
        return {"by_name": {}, "conversion": dict(_LLMGATE_PUBLIC_CACHE["conversion"])}

    now = time.time()
    with _LLMGATE_CACHE_LOCK:
        if (
            _LLMGATE_PUBLIC_CACHE["origin"] == origin
            and (now - _LLMGATE_PUBLIC_CACHE["fetched_at"]) < _LLMGATE_CACHE_TTL_SEC
            and _LLMGATE_PUBLIC_CACHE["by_name"]
        ):
            return {
                "by_name": _LLMGATE_PUBLIC_CACHE["by_name"],
                "conversion": _LLMGATE_PUBLIC_CACHE["conversion"],
            }

    by_name: Dict[str, Dict[str, Any]] = {}
    conversion = dict(_LLMGATE_PUBLIC_CACHE["conversion"])
    try:
        with httpx.Client(timeout=5.0) as client:
            res_models = client.get(f"{origin}/api/v1/public/models")
            if res_models.status_code == 200:
                by_name = _build_llmgate_pricing_map(res_models.json())
            res_pricing = client.get(f"{origin}/api/v1/public/pricing")
            if res_pricing.status_code == 200:
                p_json = res_pricing.json()
                p_inner = p_json.get("data") if isinstance(p_json.get("data"), dict) else p_json
                conv = p_inner.get("conversion")
                if isinstance(conv, dict) and conv.get("vnd_per_credit"):
                    conversion = conv
        if by_name:
            with _LLMGATE_CACHE_LOCK:
                _LLMGATE_PUBLIC_CACHE["fetched_at"] = time.time()
                _LLMGATE_PUBLIC_CACHE["origin"] = origin
                _LLMGATE_PUBLIC_CACHE["by_name"] = by_name
                _LLMGATE_PUBLIC_CACHE["conversion"] = conversion
    except Exception:
        pass
    return {"by_name": by_name, "conversion": conversion}


async def fetch_llmgate_models_with_pricing(
    api_key: str,
    base_url: str = "https://llmgate.app/v1",
    force_refresh_pricing: bool = True,
) -> Dict[str, Any]:
    """Truy vấn danh sách model từ /v1/models kèm bảng giá công khai từ LLMGate."""
    url = f"{base_url.rstrip('/')}/models"
    headers = {"Authorization": f"Bearer {api_key}"}
    models: List[str] = []
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.get(url, headers=headers)
            if res.status_code == 200:
                data = res.json()
                models = _sort_llmgate_models([m.get("id") for m in data.get("data", []) if "id" in m])
    except Exception as e:
        console.print(f"[yellow]⚠️ Không thể tự động lấy danh sách model LLMGate: {e}[/yellow]")

    catalog = await fetch_llmgate_public_pricing(base_url, force_refresh=force_refresh_pricing)
    return {
        "models": models,
        "pricing": catalog.get("by_name", {}),
        "conversion": catalog.get("conversion", dict(_LLMGATE_PUBLIC_CACHE["conversion"])),
    }


async def fetch_llmgate_models(api_key: str, base_url: str = "https://api.llmgate.com/v1") -> List[str]:
    """Truy vấn danh sách model khả dụng từ LLMGate API."""
    res = await fetch_llmgate_models_with_pricing(api_key, base_url, force_refresh_pricing=False)
    return res["models"]

async def fetch_gemini_models(api_key: str) -> List[str]:
    """Truy vấn danh sách model khả dụng từ Google Gemini API."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.get(url)
            if res.status_code == 200:
                data = res.json()
                models = []
                for m in data.get("models", []):
                    name = m.get("name", "").replace("models/", "")
                    methods = m.get("supportedGenerationMethods", [])
                    if "generateContent" in methods:
                        models.append(name)
                models.sort(reverse=True)
                return models
    except Exception as e:
        console.print(f"[yellow]⚠️ Không thể tự động lấy danh sách model Gemini: {e}[/yellow]")
    return []
