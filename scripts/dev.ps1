$ErrorActionPreference = "Stop"

py -3.11 -m uvicorn ecommerce_agent.api:app --host 127.0.0.1 --port 8000 --reload
