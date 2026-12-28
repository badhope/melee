"""共享的模型协议适配：OpenAI 兼容 / Anthropic / Gemini 的请求与响应。

`agents/llm.py`（对局选手）与 `evaluation/client.py`（评测运行）此前各自维护
一套请求构造、响应抽取和 token 用量解析，协议细节逐渐分叉。这里把三家
协议的 wire format 收拢到一处；两端只保留各自的业务语义（流式、预算、审计）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class WireError(ValueError):
    """模型响应不符合协议，或协议名称不受支持。"""


@dataclass(frozen=True)
class WireReply:
    text: str
    thinking: str = ""
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


def as_int(value: Any) -> int | None:
    if isinstance(value, (int, float)) and value >= 0:
        return int(value)
    return None


def content_text(value: Any) -> str:
    """OpenAI 兼容 content 可能是字符串，也可能是分段列表。"""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts: list[str] = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


def _system_text(messages: list[dict[str, str]]) -> str:
    parts = [str(item.get("content", "")) for item in messages if item.get("role") == "system"]
    return "\n\n".join(parts)


def openai_request(
    *,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    temperature: float,
) -> dict[str, Any]:
    return {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }


def anthropic_request(
    *,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    temperature: float,
    top_p: float | None = None,
    stop: list[str] | None = None,
) -> dict[str, Any]:
    """OpenAI messages → Anthropic /v1/messages 请求体。"""
    turns = [
        {"role": item["role"], "content": item["content"]}
        for item in messages
        if item.get("role") in ("user", "assistant")
    ]
    body: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": turns or [{"role": "user", "content": ""}],
    }
    system = _system_text(messages)
    if system:
        body["system"] = system
    body["temperature"] = temperature
    if top_p is not None:
        body["top_p"] = top_p
    if stop:
        body["stop_sequences"] = list(stop)
    return body


def gemini_request(
    *,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    temperature: float,
    top_p: float | None = None,
    stop: list[str] | None = None,
) -> dict[str, Any]:
    """OpenAI messages → Gemini :generateContent 请求体。"""
    contents = [
        {"role": "model" if item.get("role") == "assistant" else "user", "parts": [{"text": item["content"]}]}
        for item in messages
        if item.get("role") in ("user", "assistant")
    ]
    generation: dict[str, Any] = {
        "temperature": temperature,
        "maxOutputTokens": max_tokens,
    }
    if top_p is not None:
        generation["topP"] = top_p
    if stop:
        generation["stopSequences"] = list(stop)
    body: dict[str, Any] = {"contents": contents or [{"role": "user", "parts": [{"text": ""}]}]}
    system = _system_text(messages)
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    body["generationConfig"] = generation
    return body


def _usage_dict(body: dict[str, Any], key: str) -> dict[str, Any]:
    value = body.get(key) or {}
    return value if isinstance(value, dict) else {}


def decode_anthropic(body: dict[str, Any], *, strict: bool = False) -> WireReply:
    blocks = body.get("content") or []
    if not isinstance(blocks, list):
        blocks = []
    texts: list[str] = []
    thoughts: list[str] = []
    for block in blocks:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text":
            texts.append(str(block.get("text") or ""))
        elif block.get("type") == "thinking":
            thoughts.append(str(block.get("thinking") or ""))
    usage = _usage_dict(body, "usage")
    input_tokens = as_int(usage.get("input_tokens"))
    output_tokens = as_int(usage.get("output_tokens"))
    total = input_tokens + output_tokens if input_tokens is not None and output_tokens is not None else None
    return WireReply("".join(texts), "".join(thoughts).strip(), input_tokens, output_tokens, total)


def decode_gemini(body: dict[str, Any], *, strict: bool = False) -> WireReply:
    candidates = body.get("candidates") or []
    if not isinstance(candidates, list) or not candidates:
        if strict:
            raise WireError("Gemini 响应缺少 candidates")
        return WireReply("")
    first = candidates[0] if isinstance(candidates[0], dict) else {}
    content = first.get("content") if isinstance(first, dict) else {}
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        parts = []
    texts: list[str] = []
    thoughts: list[str] = []
    for part in parts:
        if not isinstance(part, dict):
            continue
        value = part.get("text", "")
        value = value if isinstance(value, str) else str(value or "")
        # Gemini 的 thought=True 是思考分片，不能混进最终正文（否则会污染 raw 与动作解析）。
        if part.get("thought"):
            thoughts.append(value)
        else:
            texts.append(value)
    meta = _usage_dict(body, "usageMetadata")
    input_tokens = as_int(meta.get("promptTokenCount"))
    output_tokens = as_int(meta.get("candidatesTokenCount"))
    total = as_int(meta.get("totalTokenCount"))
    if total is None and input_tokens is not None and output_tokens is not None:
        total = input_tokens + output_tokens
    return WireReply("".join(texts), "".join(thoughts).strip(), input_tokens, output_tokens, total)


def decode_openai(body: dict[str, Any], *, strict: bool = True) -> WireReply:
    choices = body.get("choices") or []
    if not isinstance(choices, list) or not choices:
        if strict:
            raise WireError("模型响应缺少 choices")
        return WireReply("")
    first = choices[0] if isinstance(choices[0], dict) else {}
    message = first.get("message") if isinstance(first, dict) else {}
    if not isinstance(message, dict):
        message = {}
    usage = _usage_dict(body, "usage")
    input_tokens = as_int(usage.get("prompt_tokens"))
    output_tokens = as_int(usage.get("completion_tokens"))
    total = as_int(usage.get("total_tokens"))
    return WireReply(
        content_text(message.get("content")),
        "",
        input_tokens,
        output_tokens,
        total,
    )


def decode_reply(protocol: str, body: dict[str, Any], *, strict: bool = True) -> WireReply:
    if protocol == "openai":
        return decode_openai(body, strict=strict)
    if protocol == "anthropic":
        return decode_anthropic(body, strict=strict)
    if protocol == "gemini":
        return decode_gemini(body, strict=strict)
    raise WireError(f"不支持的模型协议：{protocol}")
