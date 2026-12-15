PYTHON ?= python3
VENV ?= .venv
VENV_PY := $(VENV)/bin/python3
PY_CMD = $(if $(wildcard $(VENV_PY)),$(VENV_PY),$(PYTHON))

.PHONY: bootstrap dev test check

bootstrap:
	@if [ ! -x "$(VENV_PY)" ]; then "$(PYTHON)" -m venv "$(VENV)"; fi
	"$(VENV_PY)" -m pip install -r requirements.txt
	"$(VENV_PY)" -m pip check

dev:
	@"$(PY_CMD)" tools/runninghub/rh_mcp_server.py

test:
	"$(PY_CMD)" -m unittest discover -s tests -v

check: test
	"$(PY_CMD)" -m compileall -q scripts tools tests
	"$(PY_CMD)" scripts/maoziqi_workflow_cli.py --help >/dev/null
	"$(PY_CMD)" tools/runninghub/rh_tool.py generate budget --help >/dev/null
	@echo "[ALL CHECKS PASSED]"
