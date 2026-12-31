# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS pipeline
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PROJECT_ENVIRONMENT=/opt/olist-venv \
    PATH="/opt/olist-venv/bin:$PATH" SPARK_LOCAL_IP=127.0.0.1 OLIST_PROJECT_DIR=/app
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates openjdk-17-jre-headless \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir uv==0.13.9 \
    && useradd --create-home --uid 1000 olist
WORKDIR /app
COPY --chown=olist:olist . .
RUN UV_NO_CACHE=1 uv sync --locked --no-editable
RUN mkdir -p /etc/ssl/certs/java \
    && update-ca-certificates -f >/dev/null \
    && cp /etc/ssl/certs/java/cacerts /opt/olist-cacerts \
    && chmod 644 /opt/olist-cacerts
RUN test -s /opt/olist-cacerts \
    && keytool -list -keystore /opt/olist-cacerts -storepass changeit >/dev/null
ENV JAVA_TOOL_OPTIONS="-Djavax.net.ssl.trustStore=/opt/olist-cacerts -Djavax.net.ssl.trustStorePassword=changeit"
USER olist
CMD ["python", "-m", "olist_pipeline.cli", "--help"]

FROM pipeline AS streaming
USER root
RUN UV_NO_CACHE=1 uv sync --locked --group streaming --no-editable
RUN test -s /opt/olist-cacerts \
    && keytool -list -keystore /opt/olist-cacerts -storepass changeit >/dev/null
USER olist

FROM pipeline AS orchestrator
USER root
ARG AIRFLOW_VERSION=3.1.8
RUN install -d -o olist -g olist /home/olist/airflow \
    && uv venv /opt/airflow-venv \
    && UV_NO_CACHE=1 uv pip install --python /opt/airflow-venv/bin/python "apache-airflow==${AIRFLOW_VERSION}" \
       --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-3.12.txt"
ENV AIRFLOW_HOME=/home/olist/airflow AIRFLOW__CORE__DAGS_FOLDER=/app/airflow/dags \
    AIRFLOW__CORE__LOAD_EXAMPLES=false
USER olist
CMD ["/opt/airflow-venv/bin/airflow", "standalone"]
