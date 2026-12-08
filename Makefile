PY ?= python3

.PHONY: install build check test all

install:            ## install Python dependencies
	$(PY) -m pip install -r requirements.txt

build:              ## silver -> gold, MCP data, dashboard
	$(PY) pipeline/build.py

check:              ## rebuild in a temp folder and diff against committed outputs
	$(PY) pipeline/build.py --check

test:               ## data-quality tests + MCP server tests (35 + 75 cases)
	$(PY) -m unittest discover tests
	$(PY) mcp_server/tests/uat_35.py > /dev/null && echo "MCP uat_35: all passed"
	@out=$$($(PY) mcp_server/tests/uat_75.py); rc=$$?; echo "MCP uat_75: $$(echo "$$out" | tail -1)"; exit $$rc

all: build check test
