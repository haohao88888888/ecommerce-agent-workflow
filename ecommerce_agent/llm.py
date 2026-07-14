from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class LLMSettings:
    provider: str = "deterministic"
    model: str = "local-deterministic"
    api_key: str | None = None
    base_url: str = "https://api.openai.com/v1"
    timeout_seconds: float = 20.0
    allow_network: bool = True

    @classmethod
    def from_env(cls) -> "LLMSettings":
        provider = os.getenv("ECOM_AGENT_LLM_PROVIDER", "deterministic").strip() or "deterministic"
        allow_network = os.getenv("ECOM_AGENT_LLM_ALLOW_NETWORK", "1").strip() not in {"0", "false", "False"}
        return cls(
            provider=provider,
            model=os.getenv("ECOM_AGENT_LLM_MODEL", "gpt-4.1-mini"),
            api_key=os.getenv("ECOM_AGENT_LLM_API_KEY") or os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("ECOM_AGENT_LLM_BASE_URL", "https://api.openai.com/v1"),
            timeout_seconds=float(os.getenv("ECOM_AGENT_LLM_TIMEOUT", "20")),
            allow_network=allow_network,
        )


class DeterministicLLMProvider:
    def __init__(self, settings: LLMSettings | None = None):
        self.settings = settings or LLMSettings()
        self.last_mode = "deterministic"
        self.last_audit: dict[str, object] = {}

    def generate_copy(
        self,
        task: str,
        product_name: str,
        selling_points: str,
        reference_titles: list[str],
        prompt_version: str = "copywriter_v1",
    ) -> str:
        refs = "、".join(reference_titles) if reference_titles else "运营规范"
        points = selling_points.replace(";", "、")
        output = (
            f"{product_name} 主推 {points}。"
            f"建议话术：先讲用户场景，再给出活动权益，最后提醒以页面展示为准。参考：{refs}。"
        )
        input_text = f"{task}\n{product_name}\n{selling_points}\n{refs}"
        input_tokens = estimate_tokens(input_text)
        output_tokens = estimate_tokens(output)
        self.last_mode = "deterministic"
        self.last_audit = {
            "provider": self.settings.provider,
            "model": self.settings.model,
            "mode": self.last_mode,
            "prompt_version": prompt_version,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "estimated_cost": 0.0,
            "estimated": True,
            "fallback_reason": None,
        }
        return output


class OpenAICompatibleLLMProvider:
    def __init__(self, settings: LLMSettings):
        self.settings = settings
        self.fallback = DeterministicLLMProvider(settings)
        self.last_mode = "configured"
        self.last_audit: dict[str, object] = {}

    def generate_copy(
        self,
        task: str,
        product_name: str,
        selling_points: str,
        reference_titles: list[str],
        prompt_version: str = "copywriter_v1",
    ) -> str:
        if not self.settings.allow_network or not self.settings.api_key:
            return self._fallback_copy(task, product_name, selling_points, reference_titles, prompt_version, "network_disabled_or_missing_key")

        prompt = (
            "你是电商运营 AI 助手。请基于商品卖点和引用标题生成合规客服/直播话术，"
            "不要使用绝对化承诺，不要编造数据。\n"
            f"任务：{task}\n商品：{product_name}\n卖点：{selling_points}\n引用：{'、'.join(reference_titles)}"
        )
        payload = {
            "model": self.settings.model,
            "messages": [
                {"role": "system", "content": "你只输出一段中文运营话术。"},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
        request = urllib.request.Request(
            f"{self.settings.base_url.rstrip('/')}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.settings.timeout_seconds) as response:
                data = json.loads(response.read().decode("utf-8"))
            output = data["choices"][0]["message"]["content"].strip()
            usage = data.get("usage", {})
            input_tokens = int(usage.get("prompt_tokens") or estimate_tokens(prompt))
            output_tokens = int(usage.get("completion_tokens") or estimate_tokens(output))
            self.last_mode = "network"
            self.last_audit = {
                "provider": self.settings.provider,
                "model": self.settings.model,
                "mode": self.last_mode,
                "prompt_version": prompt_version,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": int(usage.get("total_tokens") or input_tokens + output_tokens),
                "estimated_cost": estimate_cost(self.settings.model, input_tokens, output_tokens),
                "estimated": not bool(usage),
                "fallback_reason": None,
            }
            return output
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError):
            return self._fallback_copy(task, product_name, selling_points, reference_titles, prompt_version, "request_failed")

    def _fallback_copy(
        self,
        task: str,
        product_name: str,
        selling_points: str,
        reference_titles: list[str],
        prompt_version: str,
        reason: str,
    ) -> str:
        output = self.fallback.generate_copy(task, product_name, selling_points, reference_titles, prompt_version)
        self.last_mode = "fallback"
        self.last_audit = {**self.fallback.last_audit, "mode": self.last_mode, "fallback_reason": reason}
        return output


def build_llm_provider(settings: LLMSettings | None = None):
    settings = settings or LLMSettings.from_env()
    if settings.provider == "openai_compatible":
        return OpenAICompatibleLLMProvider(settings)
    return DeterministicLLMProvider(settings)


def estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    input_rate = 0.00000015
    output_rate = 0.0000006
    if "gpt-4.1" not in model:
        input_rate = 0.0000001
        output_rate = 0.0000002
    return round(input_tokens * input_rate + output_tokens * output_rate, 8)
