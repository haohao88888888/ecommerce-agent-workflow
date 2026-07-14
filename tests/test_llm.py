from ecommerce_agent.llm import DeterministicLLMProvider, LLMSettings, build_llm_provider


def test_deterministic_provider_generates_grounded_copy():
    provider = DeterministicLLMProvider()

    text = provider.generate_copy(
        task="生成客服话术",
        product_name="夏季防晒喷雾",
        selling_points="清爽不黏腻;便携;适合补涂",
        reference_titles=["客服物流延迟回复 SOP"],
    )

    assert "夏季防晒喷雾" in text
    assert "客服物流延迟回复 SOP" in text


def test_build_llm_provider_uses_openai_compatible_when_configured(monkeypatch):
    monkeypatch.setenv("ECOM_AGENT_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("ECOM_AGENT_LLM_API_KEY", "test-key")
    monkeypatch.setenv("ECOM_AGENT_LLM_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("ECOM_AGENT_LLM_MODEL", "test-model")

    provider = build_llm_provider()

    assert provider.settings.provider == "openai_compatible"
    assert provider.settings.model == "test-model"


def test_openai_compatible_provider_falls_back_when_disabled_network():
    settings = LLMSettings(
        provider="openai_compatible",
        model="test-model",
        api_key="test-key",
        base_url="https://example.test/v1",
        timeout_seconds=0.01,
        allow_network=False,
    )
    provider = build_llm_provider(settings)

    text = provider.generate_copy(
        task="生成客服话术",
        product_name="夏季防晒喷雾",
        selling_points="清爽不黏腻;便携",
        reference_titles=["客服物流延迟回复 SOP"],
    )

    assert "夏季防晒喷雾" in text
    assert provider.last_mode == "fallback"
