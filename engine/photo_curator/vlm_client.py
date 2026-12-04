from __future__ import annotations

import base64
import io
import json
import random
import threading
import time
from typing import Any
from urllib.parse import urlparse

import requests
from PIL import Image, ImageDraw

from .config import ApiConfig
from .db import CuratorDB


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("Empty response text from model")

    # Strip markdown code fences if present
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Balanced-brace fallback for models emitting prose around JSON
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        esc = False
        for idx in range(start, len(text)):
            ch = text[idx]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[start : idx + 1]
                        try:
                            parsed = json.loads(candidate)
                            if isinstance(parsed, dict):
                                return parsed
                        except json.JSONDecodeError:
                            break
        start = text.find("{", start + 1)

    raise ValueError(f"Could not extract JSON object from model response: {text[:240]}")


def _normalize_url(base_url: str, suffix: str, default_prefix: str = "") -> str:
    clean = (base_url or "").strip().rstrip("/")
    if not clean:
        raise ValueError("API base_url is required")
    if clean.endswith(suffix):
        return clean
    parsed = urlparse(clean)
    if (parsed.path in ("", "/")) and default_prefix and not clean.endswith(default_prefix):
        return f"{clean}{default_prefix}{suffix}"
    return f"{clean}{suffix}"


def _build_synthetic_test_jpeg() -> bytes:
    im = Image.new("RGB", (96, 64), (24, 30, 42))
    draw = ImageDraw.Draw(im)
    draw.rectangle([12, 12, 84, 52], fill=(217, 155, 67), outline=(244, 241, 234), width=2)
    draw.ellipse([36, 20, 60, 44], fill=(52, 179, 126))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


class UniversalVisionClient:
    """Multi-format multimodal client supporting OpenAI Chat/Responses, Anthropic, Gemini & Ollama."""

    def __init__(self, db: CuratorDB | None, api_config: ApiConfig, max_retries: int = 3) -> None:
        self.db = db
        self.api = api_config
        self.max_retries = max_retries
        self._local = threading.local()

    def _get_session(self) -> requests.Session:
        sess = getattr(self._local, "session", None)
        if sess is None:
            sess = requests.Session()
            self._local.session = sess
        return sess

    @staticmethod
    def encode_b64(raw_bytes: bytes) -> str:
        return base64.b64encode(raw_bytes).decode("ascii")

    @staticmethod
    def encode_jpeg_data_url(raw_bytes: bytes) -> str:
        return "data:image/jpeg;base64," + base64.b64encode(raw_bytes).decode("ascii")

    def _log_usage(
        self,
        stage: str,
        model: str,
        num_images: int,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        latency_ms: int,
        status: str,
        error: str | None = None,
    ) -> None:
        if self.db is not None:
            self.db.log_api_usage(
                stage=stage,
                model=model,
                num_images=num_images,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
                status=status,
                error=error,
            )

    def _send_once(
        self,
        *,
        model: str,
        prompt: str,
        image_bytes_list: list[bytes],
        schema_name: str,
        schema: dict[str, Any],
        max_tokens: int,
        temperature: float,
    ) -> tuple[dict[str, Any], int, int, int]:
        fmt = self.api.format
        sess = self._get_session()
        extra_headers = dict(self.api.extra_headers or {})
        timeout = self.api.timeout_sec

        if fmt == "local_only":
            raise ValueError("API format is set to 'local_only'; remote Vision LLM calls are disabled.")

        if fmt == "openai_compatible":
            url = _normalize_url(self.api.base_url, "/chat/completions", "/v1")
            headers = {"Content-Type": "application/json", **extra_headers}
            if self.api.api_key:
                headers.setdefault("Authorization", f"Bearer {self.api.api_key}")
            content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
            for raw in image_bytes_list:
                content.append({"type": "image_url", "image_url": {"url": self.encode_jpeg_data_url(raw)}})

            base_body = {
                "model": model,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": content}],
            }
            # Try strict json_schema -> fallback json_object -> fallback raw JSON prompt
            attempts = [
                {
                    **base_body,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": schema_name, "strict": True, "schema": schema},
                    },
                },
                {**base_body, "response_format": {"type": "json_object"}},
                base_body,
            ]
            resp = None
            for idx, payload in enumerate(attempts):
                resp = sess.post(url, headers=headers, json=payload, timeout=timeout)
                if resp.status_code in (400, 422) and idx < len(attempts) - 1:
                    continue
                break
            assert resp is not None
            if resp.status_code != 200:
                raise _HttpStatusError(resp.status_code, resp.text)
            body = resp.json()
            usage = body.get("usage") or {}
            pt = int(usage.get("prompt_tokens") or 0)
            ct = int(usage.get("completion_tokens") or 0)
            tt = int(usage.get("total_tokens") or (pt + ct))
            choices = body.get("choices") or []
            if not choices:
                raise ValueError(f"Empty choices in OpenAI response: {json.dumps(body)[:240]}")
            msg = choices[0].get("message", {}).get("content", "")
            if isinstance(msg, list):
                msg = "".join(p.get("text", "") for p in msg if isinstance(p, dict))
            return (_extract_json_object(str(msg)), pt, ct, tt)

        if fmt == "openai_responses":
            url = _normalize_url(self.api.base_url, "/responses", "/v1")
            headers = {"Content-Type": "application/json", **extra_headers}
            if self.api.api_key:
                headers.setdefault("Authorization", f"Bearer {self.api.api_key}")
            input_content: list[dict[str, Any]] = [{"type": "input_text", "text": prompt}]
            for raw in image_bytes_list:
                input_content.append({"type": "input_image", "image_url": self.encode_jpeg_data_url(raw)})

            base_body = {
                "model": model,
                "temperature": temperature,
                "max_output_tokens": max_tokens,
                "input": [{"role": "user", "content": input_content}],
            }
            attempts = [
                {
                    **base_body,
                    "text": {
                        "format": {
                            "type": "json_schema",
                            "name": schema_name,
                            "strict": True,
                            "schema": schema,
                        }
                    },
                },
                {**base_body, "text": {"format": {"type": "json_object"}}},
                base_body,
            ]
            resp = None
            for idx, payload in enumerate(attempts):
                resp = sess.post(url, headers=headers, json=payload, timeout=timeout)
                if resp.status_code in (400, 422) and idx < len(attempts) - 1:
                    continue
                break
            assert resp is not None
            if resp.status_code != 200:
                raise _HttpStatusError(resp.status_code, resp.text)
            body = resp.json()
            usage = body.get("usage") or {}
            pt = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
            ct = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
            tt = int(usage.get("total_tokens") or (pt + ct))
            out_text = body.get("output_text") or ""
            if not out_text:
                parts: list[str] = []
                for item in body.get("output") or []:
                    for c in item.get("content") or []:
                        if isinstance(c, dict) and c.get("text"):
                            parts.append(str(c["text"]))
                out_text = "".join(parts)
            return (_extract_json_object(out_text), pt, ct, tt)

        if fmt == "anthropic":
            url = _normalize_url(self.api.base_url, "/messages", "/v1")
            headers = {
                "Content-Type": "application/json",
                "anthropic-version": "2023-06-01",
                **extra_headers,
            }
            if self.api.api_key:
                headers.setdefault("x-api-key", self.api.api_key)
            blocks: list[dict[str, Any]] = []
            for raw in image_bytes_list:
                blocks.append(
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/jpeg",
                            "data": self.encode_b64(raw),
                        },
                    }
                )
            schema_prompt = (
                f"{prompt}\n\nReturn ONLY raw JSON strictly matching this schema:\n"
                f"{json.dumps(schema, ensure_ascii=False)}"
            )
            blocks.append({"type": "text", "text": schema_prompt})
            payload = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": "You are a strict JSON API. Output only one valid JSON object matching the requested schema, with no markdown fences or commentary.",
                "messages": [{"role": "user", "content": blocks}],
            }
            resp = sess.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code != 200:
                raise _HttpStatusError(resp.status_code, resp.text)
            body = resp.json()
            usage = body.get("usage") or {}
            pt = int(usage.get("input_tokens") or 0)
            ct = int(usage.get("output_tokens") or 0)
            tt = pt + ct
            text_parts = [
                str(b.get("text", ""))
                for b in (body.get("content") or [])
                if isinstance(b, dict) and b.get("type") == "text"
            ]
            return (_extract_json_object("".join(text_parts)), pt, ct, tt)

        if fmt == "gemini":
            clean_base = self.api.base_url.rstrip("/")
            parsed_url = urlparse(clean_base)
            if parsed_url.path in ("", "/"):
                clean_base = f"{clean_base}/v1beta"
            model_ref = model if model.startswith("models/") else f"models/{model}"
            url = f"{clean_base}/{model_ref}:generateContent"
            headers = {"Content-Type": "application/json", **extra_headers}
            if self.api.api_key:
                headers.setdefault("x-goog-api-key", self.api.api_key)
            parts: list[dict[str, Any]] = [
                {
                    "text": (
                        f"{prompt}\n\nRespond strictly with one JSON object matching this schema:\n"
                        f"{json.dumps(schema, ensure_ascii=False)}"
                    )
                }
            ]
            for raw in image_bytes_list:
                parts.append(
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": self.encode_b64(raw),
                        }
                    }
                )
            payload = {
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {
                    "temperature": temperature,
                    "maxOutputTokens": max_tokens,
                    "responseMimeType": "application/json",
                },
            }
            resp = sess.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code != 200:
                raise _HttpStatusError(resp.status_code, resp.text)
            body = resp.json()
            usage = body.get("usageMetadata") or {}
            pt = int(usage.get("promptTokenCount") or 0)
            ct = int(usage.get("candidatesTokenCount") or 0)
            tt = int(usage.get("totalTokenCount") or (pt + ct))
            cands = body.get("candidates") or []
            if not cands:
                raise ValueError(f"Empty Gemini candidates: {json.dumps(body)[:240]}")
            cand_parts = cands[0].get("content", {}).get("parts", [])
            txt = "".join(str(p.get("text", "")) for p in cand_parts if isinstance(p, dict))
            return (_extract_json_object(txt), pt, ct, tt)

        if fmt == "ollama":
            clean_base = self.api.base_url.rstrip("/")
            if clean_base.endswith("/v1"):
                clean_base = clean_base[:-3]
            url = _normalize_url(clean_base, "/api/chat")
            headers = {"Content-Type": "application/json", **extra_headers}
            ollama_prompt = (
                f"{prompt}\n\nReturn ONLY valid JSON matching:\n{json.dumps(schema, ensure_ascii=False)}"
            )
            payload = {
                "model": model,
                "stream": False,
                "format": "json",
                "options": {"temperature": temperature, "num_predict": max_tokens},
                "messages": [
                    {
                        "role": "user",
                        "content": ollama_prompt,
                        "images": [self.encode_b64(raw) for raw in image_bytes_list],
                    }
                ],
            }
            resp = sess.post(url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code != 200:
                raise _HttpStatusError(resp.status_code, resp.text)
            body = resp.json()
            pt = int(body.get("prompt_eval_count") or 0)
            ct = int(body.get("eval_count") or 0)
            tt = pt + ct
            txt = str((body.get("message") or {}).get("content") or "")
            return (_extract_json_object(txt), pt, ct, tt)

        raise ValueError(f"Unsupported API format: {fmt}")

    def call_json_schema(
        self,
        *,
        stage: str,
        model: str,
        prompt: str,
        image_bytes_list: list[bytes],
        schema_name: str,
        schema: dict[str, Any],
        max_tokens: int = 900,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        if "deepseek" in model.lower() and len(image_bytes_list) > 8:
            raise ValueError(
                f"DeepSeek vision models support at most 8 images per request (got {len(image_bytes_list)})"
            )

        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            t0 = time.perf_counter()
            try:
                parsed, pt, ct, tt = self._send_once(
                    model=model,
                    prompt=prompt,
                    image_bytes_list=image_bytes_list,
                    schema_name=schema_name,
                    schema=schema,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                latency_ms = int((time.perf_counter() - t0) * 1000)
                self._log_usage(
                    stage=stage,
                    model=model,
                    num_images=len(image_bytes_list),
                    prompt_tokens=pt,
                    completion_tokens=ct,
                    total_tokens=tt,
                    latency_ms=latency_ms,
                    status="ok",
                )
                return parsed
            except _HttpStatusError as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                last_error = exc
                retryable = exc.status_code in (429, 500, 502, 503, 504)
                self._log_usage(
                    stage=stage,
                    model=model,
                    num_images=len(image_bytes_list),
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    latency_ms=latency_ms,
                    status="retry" if (retryable and attempt < self.max_retries) else "error",
                    error=str(exc)[:400],
                )
                if retryable and attempt < self.max_retries:
                    time.sleep((1.5 ** attempt) + random.uniform(0.1, 0.7))
                    continue
                raise RuntimeError(str(exc)) from exc
            except (requests.RequestException, json.JSONDecodeError, ValueError) as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                last_error = exc
                self._log_usage(
                    stage=stage,
                    model=model,
                    num_images=len(image_bytes_list),
                    prompt_tokens=0,
                    completion_tokens=0,
                    total_tokens=0,
                    latency_ms=latency_ms,
                    status="retry" if attempt < self.max_retries else "error",
                    error=str(exc)[:400],
                )
                if attempt < self.max_retries:
                    time.sleep((1.5 ** attempt) + random.uniform(0.1, 0.7))
                    continue
                raise RuntimeError(f"Vision API call failed after {self.max_retries} attempts: {exc}") from exc

        raise RuntimeError(f"Vision API call failed: {last_error}")

    def test_connection(self, model: str | None = None) -> dict[str, Any]:
        target_model = model or self.api.stage2_model
        if self.api.format == "local_only":
            return {
                "ok": True,
                "format": "local_only",
                "model": "local-offline",
                "latency_ms": 0,
                "response": {"ok": True, "mode": "local_only"},
            }
        test_img = _build_synthetic_test_jpeg()
        schema = {
            "type": "object",
            "properties": {
                "ok": {"type": "boolean"},
                "seen": {"type": "string"},
            },
            "required": ["ok", "seen"],
            "additionalProperties": False,
        }
        t0 = time.perf_counter()
        try:
            res, pt, ct, tt = self._send_once(
                model=target_model,
                prompt="Inspect this test image. Respond strictly in JSON with ok=true and seen describing what shapes/colors appear.",
                image_bytes_list=[test_img],
                schema_name="vision_api_smoke_test",
                schema=schema,
                max_tokens=150,
                temperature=0.0,
            )
            return {
                "ok": True,
                "format": self.api.format,
                "model": target_model,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "tokens": {"prompt": pt, "completion": ct, "total": tt},
                "response": res,
            }
        except Exception as exc:
            return {
                "ok": False,
                "format": self.api.format,
                "model": target_model,
                "latency_ms": int((time.perf_counter() - t0) * 1000),
                "error": str(exc),
            }


class _HttpStatusError(RuntimeError):
    def __init__(self, status_code: int, text: str) -> None:
        self.status_code = status_code
        super().__init__(f"HTTP {status_code}: {(text or '')[:360]}")
