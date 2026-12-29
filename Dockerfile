FROM python:3.12-slim AS pipeline
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY dbt ./dbt
RUN useradd --create-home pipeline && chown -R pipeline dbt
USER pipeline
ENV DBT_PROJECT_DIR=/app/dbt DBT_PROFILES_DIR=/app/dbt
CMD ["bristol-air", "load-live"]


# Airflow and dbt need conflicting versions of some packages, so the pipeline gets its own
# virtual environment and Airflow calls its commands.
FROM apache/airflow:3.1.0-python3.12 AS airflow
USER root
RUN mkdir -p /opt/pipeline /tmp/build && chown airflow /opt/pipeline /tmp/build
USER airflow
COPY --chown=airflow pyproject.toml /tmp/build/
COPY --chown=airflow src /tmp/build/src
RUN python -m venv /opt/pipeline/venv \
    && /opt/pipeline/venv/bin/pip install --no-cache-dir /tmp/build \
    && ln -s /opt/pipeline/venv/bin/dbt /opt/pipeline/venv/bin/bristol-air /home/airflow/.local/bin/
COPY --chown=airflow dbt /opt/pipeline/dbt
COPY airflow/dags /opt/airflow/dags
ENV DBT_PROJECT_DIR=/opt/pipeline/dbt AIRFLOW__CORE__LOAD_EXAMPLES=False
