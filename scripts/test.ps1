$ErrorActionPreference = "Stop"

py -3.11 -m pytest -q
py -3.11 -m compileall ecommerce_agent tests
py -3.11 -m ecommerce_agent.cli --db :memory: smoke-eval
py -3.11 -m ecommerce_agent.cli --db :memory: eval --variant multi_agent --limit 150
