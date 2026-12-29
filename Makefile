RUN = docker compose run --rm pipeline
HISTORY_URL = https://maps.bristol.gov.uk/opendata/ContinuousAirQuality1993-2025.zip
SAMPLE = data/sample/bristol_winter_2024_25.zip

.PHONY: demo history load live build airflow psql test down

demo:  ## Load the sample data and build every model
	docker compose build pipeline
	$(RUN) bristol-air load-csv $(SAMPLE)
	$(RUN) dbt build

history:  ## Download and load the full official history, then build
	curl --fail --location --output data/history.zip $(HISTORY_URL)
	$(MAKE) load FILE=data/history.zip
	$(MAKE) build

load:  ## Load another history file: make load FILE=data/readings.zip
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
