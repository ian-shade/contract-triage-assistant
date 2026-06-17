.PHONY: install test eval app cli samples clean

install:
	pip3 install -e ".[app,eval,dev]"

samples:
	python3 data/generate_samples.py

test:
	python3 -m pytest -q

eval:
	python3 -m evals.run_eval

app:
	python3 -m streamlit run src/contract_triage/interface/streamlit_app.py

cli:
	python3 -m contract_triage.interface.cli data/contracts/of_long_payment.txt

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} + ; rm -rf evals/results
