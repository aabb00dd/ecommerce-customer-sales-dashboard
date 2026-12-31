#!/usr/bin/env bash
# Azure Run Command runs this script as root on the private-ingress demo VM.
set -Eeuo pipefail
umask 077

revision=${1:?repository revision}
storage=${2:?ADLS account}
pg_host=${3:?PostgreSQL host}
pg_database=${4:?PostgreSQL database}
client_id=${5:?managed identity client ID}
pg_user=${6:?managed identity login}
[[ "$revision" =~ ^[0-9a-f]{40}$ && "$storage" =~ ^[a-z0-9]{3,24}$ ]]
[[ "$pg_database" == olist ]]
[[ "$pg_host" == olist-postgres || "$pg_host" =~ ^[a-z0-9-]+\.postgres\.database\.azure\.com$ ]]
[[ "$client_id" =~ ^[a-f0-9-]{36}$ && "$pg_user" =~ ^olist-[a-z0-9]+-worker$ ]]

workspace=/var/lib/olist-demo
evidence=$workspace/evidence
export AZCOPY_AUTO_LOGIN_TYPE=MSI AZCOPY_MSI_CLIENT_ID="$client_id"
export AZCOPY_LOG_LOCATION="$workspace/azcopy/logs" AZCOPY_JOB_PLAN_LOCATION="$workspace/azcopy/jobs"
blob="https://$storage.blob.core.windows.net"
install -d -m 755 "$workspace"
install -d -m 700 "$evidence" "$AZCOPY_LOG_LOCATION" "$AZCOPY_JOB_PLAN_LOCATION"
# Keep the provisioner output compact. Collect the workflow logs privately from ADLS.
on_exit() {
    status=$?
    printf '%s exit=%s\n' "$(date -u +%FT%TZ)" "$status" > "$evidence/worker-status.txt"
    if command -v azcopy >/dev/null; then
        azcopy copy "$evidence/*" "$blob/olist-evidence" --recursive=true --overwrite=true \
        --output-level=quiet || true
    fi
    if (( status != 0 )); then
        echo 'OLIST_DEMO_FAILED'
    fi
}
trap on_exit EXIT
trap 'printf "Worker command failed at line %s (status %s)\n" "$LINENO" "$?" >&2' ERR

date -u +%FT%TZ > "$evidence/started-utc.txt"
cd "$workspace"
cloud-init status --wait > "$evidence/cloud-init.txt" 2>&1
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq > "$evidence/bootstrap.log" 2>&1
apt-get install -y --no-install-recommends docker.io curl jq unzip ca-certificates \
    >> "$evidence/bootstrap.log" 2>&1
systemctl start docker

if ! command -v azcopy >/dev/null; then
    azcopy_version=10.34.4
    azcopy_archive="azcopy_linux_amd64_${azcopy_version}.tar.gz"
    curl -fsSL --retry 3 \
        "https://github.com/Azure/azure-storage-azcopy/releases/download/v${azcopy_version}/${azcopy_archive}" \
        -o "$azcopy_archive"
    printf '%s  %s\n' \
        '7116b1faf2c2174ff1d4fb663b15f43212828d931b92c5c3e35aa12c047d7a01' \
        "$azcopy_archive" | sha256sum --check --status
    tar -xzf "$azcopy_archive" --no-same-owner
    install -m 755 "azcopy_linux_amd64_${azcopy_version}/azcopy" /usr/local/bin/azcopy
fi
azcopy --version > "$evidence/azcopy-version.txt"

# The VM fallback keeps PostgreSQL on a dedicated Docker network with no published port.
# The container and fresh password disappear with the VM at the end of the run.
network_args=()
pg_sslmode=verify-full
vm_postgres_password=
if [[ "$pg_host" == olist-postgres ]]; then
    pg_user=olist
    pg_sslmode=disable
    vm_postgres_password=$(openssl rand -hex 32)
    docker network create olist-demo > "$evidence/postgres-bootstrap.log" 2>&1
    POSTGRES_PASSWORD="$vm_postgres_password" docker run --detach --name "$pg_host" \
        --network olist-demo -e "POSTGRES_USER=$pg_user" -e "POSTGRES_DB=$pg_database" \
        -e POSTGRES_PASSWORD -e POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256 postgres:16-bookworm \
        >> "$evidence/postgres-bootstrap.log" 2>&1
    network_args=(--network olist-demo)
fi

# The commit and original source bytes are fixed for the duration of a run.
curl -fsSL --retry 3 \
    "https://codeload.github.com/aabb00dd/ecommerce-customer-sales-dashboard/tar.gz/$revision" \
    -o project.tar.gz
install -d -m 755 project
tar -xzf project.tar.gz -C project --strip-components=1
cd project
install -d -m 755 data/raw data/replay data/lake
chown -R 1000:1000 data
curl -fsSL --retry 3 'https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce' \
    -o "$workspace/olist.zip"
printf '%s  %s\n' '967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784' \
    "$workspace/olist.zip" | sha256sum --check > "$evidence/source-checksum.txt"
unzip -q -o "$workspace/olist.zip" '*.csv' -d data/raw
chmod a+r data/raw/*.csv
test "$(find data/raw -maxdepth 1 -name '*.csv' | wc -l)" -eq 9

for attempt in {1..12}; do
    if azcopy list "$blob/olist" --output-type=json > "$evidence/storage-ready.json" 2>&1; then
        break
    fi
    if (( attempt == 12 )); then
        exit 1
    fi
    sleep 10
done

azcopy copy 'data/raw/*' "$blob/olist/raw/olist" --recursive=true --overwrite=false \
    > "$evidence/raw-upload.log" 2>&1
docker build --target pipeline -t olist-pipeline:demo . > "$evidence/image-build.log" 2>&1

# Refresh the Entra token for each managed-database invocation.
run_pipeline() {
    local postgres_auth=$vm_postgres_password
    if [[ -z "$postgres_auth" ]]; then
        postgres_auth=$(curl -fsS --noproxy '*' -G -H 'Metadata: true' \
            --data-urlencode 'api-version=2018-02-01' \
            --data-urlencode 'resource=https://ossrdbms-aad.database.windows.net' \
            --data-urlencode "client_id=$client_id" \
            'http://169.254.169.254/metadata/identity/oauth2/token' | jq -er .access_token)
    fi
    PGPASSWORD="$postgres_auth" docker run --rm "${network_args[@]}" \
        -e PGPASSWORD -e "PGHOST=$pg_host" -e "PGDATABASE=$pg_database" -e "PGUSER=$pg_user" \
        -e "PGSSLMODE=$pg_sslmode" -e PGSSLROOTCERT=/etc/ssl/certs/ca-certificates.crt \
        -e SPARK_DRIVER_MEMORY=2g -e DBT_LOG_PATH=/app/data/dbt \
        -v "$PWD/data:/app/data" olist-pipeline:demo "$@"
}

for attempt in {1..12}; do
    if run_pipeline python -c 'import psycopg; print(psycopg.connect(connect_timeout=8).info.server_version)' \
            > "$evidence/postgres-server-version.txt" 2>&1; then
        break
    fi
    if (( attempt == 12 )); then
        exit 1
    fi
    sleep 10
done

run_pipeline python -m olist_pipeline.cli run --batch 2018-10-29 > "$evidence/bootstrap-pipeline.log" 2>&1
head -101 data/raw/olist_order_payments_dataset.csv > data/replay/olist_order_payments_dataset.csv
chmod a+r data/replay/olist_order_payments_dataset.csv
run_pipeline python -m olist_pipeline.cli run --batch 2018-10-30 --input data/replay \
    > "$evidence/incremental-pipeline.log" 2>&1
run_pipeline python -m olist_pipeline.cli run --batch 2018-10-30 --input data/replay \
    > "$evidence/repeated-batch.log" 2>&1
grep -q '"event": "batch_skipped"' "$evidence/repeated-batch.log"
jq -Rc 'fromjson? | select(.event == "batch_published" or .event == "batch_skipped" or .info.code == "Z023" or .info.code == "E047") |
    if .event then {event, batch, watermark, quality} else {dbt: (.data | {stats, stat_line})} end' \
    "$evidence/bootstrap-pipeline.log" "$evidence/incremental-pipeline.log" "$evidence/repeated-batch.log" \
    > "$evidence/pipeline-checks.jsonl"
run_pipeline python -m olist_pipeline.reconcile > "$evidence/kpi-reconciliation.json"
release_path=$(run_pipeline python -m olist_pipeline.export)
release_id=${release_path##*/}
[[ "$release_id" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{8}T[0-9]{12}Z$ ]]
host_release="data/lake/exports/$release_id"
cp "$host_release/_READY.json" "$evidence/release-manifest.json"
printf '%s\n' "$revision" > "$evidence/revision.txt"

run_pipeline python -c '
import json
import psycopg
with psycopg.connect() as conn:
    batches = conn.execute("select batch_date, stage from pipeline_ops.batch order by batch_date").fetchall()
    results = conn.execute("select status, count(*) from pipeline_ops.attempt group by status").fetchall()
    assert [stage for _, stage in batches] == ["published", "published"]
    assert dict(results).get("skipped") == 1
    print(json.dumps({"batches": batches, "attempts": dict(results)}, default=str))
' > "$evidence/postgres-run-history.json"

for layer in bronze silver; do
    azcopy copy "data/lake/$layer/*" "$blob/olist/$layer" --recursive=true --overwrite=false \
        > "$evidence/$layer-upload.log" 2>&1
done
azcopy copy "$host_release/*.parquet" "$blob/olist-gold/exports/$release_id" --overwrite=false \
    > "$evidence/gold-upload.log" 2>&1
azcopy copy "$host_release/_READY.json" "$blob/olist-gold/exports/$release_id/_READY.json"     --overwrite=false >> "$evidence/gold-upload.log" 2>&1
for layer in raw bronze silver gold; do
    awk -v layer="$layer" '/^Number of File Transfers Completed:|^Number of File Transfers Failed:/ {
        print layer ": " $0
    }' "$evidence/$layer-upload.log"
done > "$evidence/adls-transfers.txt"
remote_release="$blob/olist-gold/exports/$release_id"
azcopy list "$remote_release" --machine-readable --output-type=json > "$evidence/gold-inventory.json"
jq -s '
    map(select(.MessageType == "ListObject") | .MessageContent | fromjson | .Path | split("/")[-1])
    | sort
' "$evidence/gold-inventory.json" > "$evidence/gold-files.json"
jq -e --slurpfile names "$evidence/gold-files.json" '
    (((.tables | keys | map(. + ".parquet")) + ["_READY.json"]) | sort) == $names[0]
' "$evidence/release-manifest.json" >/dev/null
azcopy copy "$remote_release/_READY.json" "$workspace/uploaded-ready.json" --output-level=quiet
cmp "$workspace/uploaded-ready.json" "$evidence/release-manifest.json"
azcopy copy "$evidence/*" "$blob/olist-evidence" --recursive=true --overwrite=true --output-level=quiet

# Run Command only retains 4 KiB of output. Return a compact, allowlisted receipt.
receipt=$(jq -cn \
    --arg revision "$revision" \
    --arg started "$(cat "$evidence/started-utc.txt")" \
    --arg completed "$(date -u +%FT%TZ)" \
    --argjson version "$(cat "$evidence/postgres-server-version.txt")" \
    --slurpfile release "$evidence/release-manifest.json" \
    --slurpfile files "$evidence/gold-files.json" \
    --slurpfile checks "$evidence/pipeline-checks.jsonl" \
    --slurpfile reconcile "$evidence/kpi-reconciliation.json" \
    --slurpfile history "$evidence/postgres-run-history.json" \
    --rawfile transfers "$evidence/adls-transfers.txt" '
    {
        $revision, started_utc:$started, completed_utc:$completed, postgres_version:$version,
        release:$release[0], reconciliation:$reconcile[0], postgres_history:$history[0],
        dbt:[$checks[] | .dbt.stats // empty],
        adls:{file_names:$files[0],manifest_matches:true,transfer_totals:($transfers|split("\n")|map(select(length>0)))}
    }'
)
[[ ${#receipt} -lt 3500 ]]
printf 'OLIST_DEMO_SUMMARY %s\n' "$receipt"
