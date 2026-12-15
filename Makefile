PYTHON ?= python3
VENV ?= .venv
VENV_PY := $(VENV)/bin/python3

.PHONY: bootstrap test check

bootstrap:
	@if [ ! -d "$(VENV)" ]; then $(PYTHON) -m venv "$(VENV)"; fi
	"$(VENV_PY)" -m pip install --upgrade pip
	"$(VENV_PY)" -m pip install -r requirements.txt

test:
	@PY_CMD="$(PYTHON)"; \
	if [ -x "$(VENV_PY)" ]; then PY_CMD="$(VENV_PY)"; fi; \
	"$$PY_CMD" -m unittest discover -s tests -v

check: test
	@PY_CMD="$(PYTHON)"; \
	if [ -x "$(VENV_PY)" ]; then PY_CMD="$(VENV_PY)"; fi; \
	"$$PY_CMD" scripts/maoziqi_workflow_cli.py --help >/dev/null && \
	"$$PY_CMD" tools/runninghub/rh_tool.py --help >/dev/null && \
	echo "[ALL CHECKS PASSED]"
