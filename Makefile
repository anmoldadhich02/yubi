PYTHON ?= python3
.PHONY: run demo test bench pressure offline
run:
	$(PYTHON) -m compileall -q src
	$(MAKE) test
	$(PYTHON) -m src.app evaluate
demo:
	$(PYTHON) -m src.app demo
test:
	$(PYTHON) -m unittest discover -s tests
bench:
	$(PYTHON) -m src.bench
pressure:
	$(PYTHON) -m src.pressure
offline:
	docker build -t callproof .
	docker run --rm --network none callproof
language:
	$(PYTHON) -m src.language
export:
	$(PYTHON) -m src.export

.PHONY: stream-bench
stream-bench:
	$(PYTHON) -m src.stream_bench
