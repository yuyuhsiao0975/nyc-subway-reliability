export LOKY_MAX_CPU_COUNT ?= 1
.PHONY: test run full serve browser
test:
	python -m unittest discover -s tests -v
run:
	python -m src.analyze
	python -m src.walkforward
	python -m src.calendar_audit
	python -m src.extensions_eval
	python -m src.publish
	$(MAKE) test
full:
	python -m src.fetch --workers 2
	python -m src.prepare --force
	python -m src.profiles
	python -m src.walkforward
	python -m src.archive_check
	python -m src.alternatives
	python -m src.return_trip
	$(MAKE) run
serve:
	python -m http.server 8000 --directory docs
browser:
	node tests/browser.cjs
