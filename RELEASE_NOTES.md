# Release notes

## Recommended next version: 2.0.1 (patch)

The project currently declares version `2.0.0` in `pyproject.toml`. This patch recommendation covers a deployment supply-chain hardening fix and release-readiness documentation; it does not change the Python API or warehouse schemas.

### Changes

- Pin the Azure worker's AzCopy bootstrap to the immutable `v10.34.4` release asset and verify its SHA-256 digest before extracting or installing it.
- Add a regression test that checks the AzCopy version, release URL, checksum, and verification-before-extraction order.
- Initialize the Java CA trust store in the container image so Spark can resolve its Kafka connector dependencies over TLS.
- Preserve the original MIT copyright attribution and add `aabb00dd` with the current year, 2026.
- Clarify README license and third-party data terms, and explicitly document project limitations.

### Verification

Run the repository's existing checks from the project root:

```sh
uv sync --locked --group analysis
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked --group analysis pytest -m 'not integration and not streaming'
uv run --locked python powerbi/validation/check_pbir.py powerbi/Olist.pbip
uv run --locked python powerbi/validation/measure_reference.py
uv run --locked python scripts/check_doc_links.py README.md docs/{architecture,business-insights,data-dictionary,governance,lineage,operations,product-history,sql-performance,streaming,verification}.md powerbi/validation/README.md
uv run --locked dbt parse --project-dir analytics --profiles-dir analytics --vars '{"enable_product_history": true}'
docker compose config --quiet
docker compose --profile streaming config --quiet
export POSTGRES_PASSWORD=local-test-password POSTGRES_PORT=55432
docker compose up -d --wait postgres
docker compose run --rm -e OLIST_INTEGRATION=1 pipeline pytest -m integration -q
docker compose down -v
docker compose --profile streaming build streaming
docker compose --profile streaming run --rm -e OLIST_STREAMING_INTEGRATION=1 streaming pytest -m streaming -q
docker compose --profile orchestration build airflow
```

The Airflow image was checked by migrating its local metadata database, listing the `olist_daily` DAG, and asserting that `airflow dags list-import-errors` returned `[]`. The governance documentation generator was compared with the checked-in lineage and data dictionary. Validation completed with Ruff clean, 10 unit tests, 2 PostgreSQL/dbt integration tests, and 1 Kafka/Spark streaming integration test passing; the integration markers each reported one skipped test. The Power BI project and all 31 declared measures passed their repository checks, and 114 local documentation links were verified.

The streaming integration fixture requires the Kafka profile. Azure deployment and Power BI Desktop interactions require separately configured external services and are not covered by these local checks.

### Known limitations

- The project analyzes the fixed 2016–2018 Olist snapshot; its replay simulates arrivals and is not a live source feed.
- Gold is rebuilt for the dataset scale. Larger or frequently changing sources need an explicit change feed and incremental Gold strategy.
- Live Azure/Fabric deployment, scheduled Fabric orchestration, OIDC deployment, Power BI refresh, and Power BI interactive checks require environment-specific setup; see [verification](docs/verification.md).
- The Olist source data is subject to its publisher's terms and is not covered by the project's MIT license.
