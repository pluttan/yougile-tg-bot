.PHONY: all install install-python install-node run run-backend run-epg run-bot dev stop clean test ai-stats ai-stats-raw

VENV := venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip

all: install run

install: install-python install-node
	@echo "Installation complete"

install-python:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -r bot/requirements.txt
	$(PIP) install -r backend/requirements.txt
	$(PIP) install watchdog

install-node:
	cd epg && npm install
	cd epg && npm install nodemon --save-dev

run:
	@echo "Starting all services..."
	@$(MAKE) run-backend
	@sleep 1
	@$(MAKE) run-epg
	@sleep 1
	@$(MAKE) run-bot

run-backend:
	@echo "Starting backend on port 8000..."
	@nohup $(PYTHON) backend/main.py > /tmp/backend.log 2>&1 &

run-epg:
	@echo "Starting EPG on port 3001..."
	@cd epg && nohup node screenshot.js > /tmp/epg.log 2>&1 &

run-bot:
	@echo "Starting bot..."
	@cd bot && ../$(PYTHON) bot.py

dev:
	@echo "Starting dev mode with auto-reload..."
	@$(MAKE) stop 2>/dev/null || true
	@$(MAKE) run-backend
	@sleep 1
	@echo "Starting EPG with auto-reload..."
	@cd epg && nohup npx nodemon --watch . --ext js,json screenshot.js > /tmp/epg.log 2>&1 &
	@sleep 1
	@cd bot && ../$(VENV)/bin/watchmedo auto-restart \
		--directory=. \
		--pattern="*.py;*.json" \
		--recursive \
		-- ../$(PYTHON) bot.py

stop:
	@echo "Stopping services..."
	@pkill -f "python.*main.py" 2>/dev/null || true
	@pkill -f "node.*screenshot.js" 2>/dev/null || true
	@pkill -f "python.*bot.py" 2>/dev/null || true
	@pkill -f "watchmedo" 2>/dev/null || true
	@echo "Services stopped"

clean:
	rm -rf $(VENV)
	rm -rf epg/node_modules
	rm -f bot/bot.db
	@echo "Cleaned"

test:
	@echo "Running pytest..."
	@cd bot && ../$(PYTHON) -m pytest -q ../tests/

ai-stats:
	@$(PYTHON) bot/ai_stats.py

ai-stats-raw:
	@$(PYTHON) bot/ai_stats.py --raw
