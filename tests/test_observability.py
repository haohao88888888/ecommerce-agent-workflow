from ecommerce_agent.db import connect_db, init_db, seed_demo_data
from ecommerce_agent.observability import ObservabilitySettings, ObservabilitySink


def test_observability_sink_records_local_trace_event():
    conn = connect_db(":memory:")
    init_db(conn)
    seed_demo_data(conn)
    sink = ObservabilitySink(ObservabilitySettings(provider="local"))

    sink.emit_trace(
        conn=conn,
        run_id="run-test",
        node="copywriter",
        event_name="llm.copy.generated",
        payload={"provider": "deterministic"},
    )

    row = conn.execute("select node, tool_name, status, output_json from events").fetchone()
    assert row["node"] == "observability"
    assert row["tool_name"] == "llm.copy.generated"
    assert row["status"] == "succeeded"
    assert "deterministic" in row["output_json"]


def test_observability_settings_reads_langfuse_env(monkeypatch):
    monkeypatch.setenv("ECOM_AGENT_OBSERVABILITY", "langfuse")
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "pk-test")
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "sk-test")
    monkeypatch.setenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    settings = ObservabilitySettings.from_env()

    assert settings.provider == "langfuse"
    assert settings.langfuse_public_key == "pk-test"
    assert settings.langfuse_host == "https://cloud.langfuse.com"
