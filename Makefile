RUN = docker compose run --rm pipeline
SAMPLE = data/sample/bristol_may_2023.csv.gz

.PHONY: demo load live build airflow psql test down

demo:  ## Load the sample data and build every model
	docker compose build pipeline
	$(RUN) bristol-air load-csv $(SAMPLE)
	$(RUN) dbt build

load:  ## Load your own export: make load FILE=data/readings.csv
	$(RUN) bristol-air load-csv $(FILE)

live:  ## Fetch the latest hour from the council
	$(RUN) bristol-air load-live

build:  ## Build and test the dbt models
	$(RUN) dbt build

airflow:  ## Start Airflow on http://localhost:8080
	docker compose --profile airflow up --build

psql:  ## Open a SQL prompt
	docker compose exec postgres sh -c 'psql -U $$POSTGRES_USER $$POSTGRES_DB'

test:  ## Run the Python tests (needs a local install and the PG* variables)
	ruff check . && ruff format --check . && pytest

down:  ## Stop everything, keeping the data
	docker compose --profile airflow --profile tools down
