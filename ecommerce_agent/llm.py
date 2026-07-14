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

    def generate_copy(
        self,
        task: str,
        product_name: str,
        selling_points: str,
        reference_titles: list[str],
    ) -> str:
        refs = "、".join(reference_titles) if reference_titles else "运营规范"
        points = selling_points.replace(";", "、")
        return (
            f"{product_name} 主推 {points}。"
            f"建议话术：先讲用户场景，再给出活动权益，最后提醒以页面展示为准。参考：{refs}。"
        )


class OpenAICompatibleLLMProvider:
    def __init__(self, settings: LLMSettings):
        self.settings = settings
        self.fallback = DeterministicLLMProvider(settings)
        self.last_mode = "configured"

    def generate_copy(
        self,
        task: str,
        product_name: str,
        selling_points: str,
        reference_titles: list[str],
    ) -> str:
        if not self.settings.allow_network or not self.settings.api_key:
            self.last_mode = "fallback"
            return self.fallback.generate_copy(task, product_name, selling_points, reference_titles)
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
            self.last_mode = "network"
            return data["choices"][0]["message"]["content"].strip()
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError):
            self.last_mode = "fallback"
            return self.fallback.generate_copy(task, product_name, selling_points, reference_titles)


def build_llm_provider(settings: LLMSettings | None = None):
    settings = settings or LLMSettings.from_env()
    if settings.provider == "openai_compatible":
        return OpenAICompatibleLLMProvider(settings)
    return DeterministicLLMProvider(settings)
