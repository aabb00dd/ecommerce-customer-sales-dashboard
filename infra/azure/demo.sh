#!/usr/bin/env bash
# Run from an authenticated Azure CLI session on Linux or WSL.
set -Eeuo pipefail
umask 077

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
az() { command "${OLIST_AZ_BIN:-az}" "$@"; }
action=${1:-preflight}
mode=${2:-full}
location=${OLIST_LOCATION:?Set OLIST_LOCATION to an eligible Azure region}
subscription=${OLIST_SUBSCRIPTION_ID:?Set OLIST_SUBSCRIPTION_ID to the Azure for Students subscription ID}
run_id=${OLIST_RUN_ID:-}
vm_size=${OLIST_VM_SIZE:-Standard_B2s}
postgres_sku=${OLIST_POSTGRES_SKU:-Standard_B1ms}
[[ "$location" =~ ^[a-z0-9]+$ && "$subscription" =~ ^[a-fA-F0-9-]{36}$ ]]

if [[ "$action" != preflight || -n "$run_id" ]]; then
    [[ "$run_id" =~ ^[a-z0-9]{5,15}$ ]] || {
        echo 'Set OLIST_RUN_ID to a new 5–15 character lowercase alphanumeric label.' >&2
        exit 2
    }
fi
group="rg-olist-demo-$run_id"
project='olist-portfolio-demo'
out="${OLIST_OUTPUT_DIR:-"$root/cloud-output"}/$run_id"
export AZURE_CORE_ONLY_SHOW_ERRORS=true

check_subscription() {
    local policies
    policies=$(az rest --subscription "$subscription" --method get \
        --url "https://management.azure.com/subscriptions/$subscription?api-version=2022-12-01" \
        --query '{state:state,offer:subscriptionPolicies.quotaId,limit:subscriptionPolicies.spendingLimit}' -o json)
    jq -e '.state == "Enabled" and (.offer | startswith("AzureForStudents")) and .limit == "On"' \
        <<< "$policies" >/dev/null || {
        echo 'Select an enabled Azure for Students subscription with its spending limit on.' >&2
        return 1
    }
    printf '%s\n' "$policies"
}

preflight() {
    local estimate_file=${1:-/dev/null}
    check_subscription
    if [[ "$mode" == full || "$mode" == vm ]]; then
        local pricing_args=()
        if [[ "$mode" == vm ]]; then
            pricing_args+=(--postgres-on-vm)
        fi
        python3 "$root/infra/azure/estimate.py" --location "$location" --vm-size "$vm_size" \
            --postgres-sku "$postgres_sku" "${pricing_args[@]}" | tee "$estimate_file"
        local family usage
        family=$(az vm list-skus --subscription "$subscription" --location "$location" \
            --resource-type virtualMachines --size "$vm_size" --all -o json \
            | jq -r --arg sku "$vm_size" '[.[] | select(.name == $sku and (any(.restrictions[]?; .type == "Location") | not))][0].family // empty')
        [[ -n "$family" ]] || {
            echo "The subscription does not show non-zonal $vm_size availability in $location." >&2
            return 1
        }
        usage=$(az vm list-usage --subscription "$subscription" --location "$location" -o json)
        jq -e --arg family "$family" '
            def available($name):
                any(.[]; .name.value == $name and ((.limit | tonumber) - (.currentValue | tonumber)) >= 2);
            available("cores") and available($family)
        ' <<< "$usage" >/dev/null || {
            echo "Two unused regional and $family cores are required in $location." >&2
            return 1
        }
    fi
    if [[ "$mode" == full ]]; then
        local pg_skus
        pg_skus=$(az postgres flexible-server list-skus --subscription "$subscription" --location "$location" -o json)
        jq -e --arg sku "$postgres_sku" 'any(.[]; any(.supportedServerEditions[]?; any(.supportedServerSkus[]?; .name == $sku)))' \
            <<< "$pg_skus" >/dev/null || {
            echo "$postgres_sku database availability could not be verified in $location." >&2
            return 1
        }
    elif [[ "$mode" == storage ]]; then
        python3 "$root/infra/azure/estimate.py" --location "$location" --storage-only | tee "$estimate_file"
    elif [[ "$mode" != vm ]]; then
        echo 'Use preflight full, preflight vm, or preflight storage.' >&2
        return 2
    fi
}

cleanup() {
    local exists tags
    exists=$(az group exists --subscription "$subscription" --name "$group" -o tsv) || return
    if [[ "$exists" == false ]]; then
        return 0
    fi
    tags=$(az group show --subscription "$subscription" --name "$group" --query tags -o json) || return
    if ! jq -e --arg project "$project" --arg run "$run_id" \
        '.project == $project and .run == $run' <<< "$tags" >/dev/null; then
        echo "Cleanup stopped because $group does not have the expected demo tags." >&2
        return 1
    fi
    az group delete --subscription "$subscription" --name "$group" --yes --no-wait || return
    az group wait --subscription "$subscription" --name "$group" --deleted --interval 10 --timeout 1200 || return
    [[ $(az group exists --subscription "$subscription" --name "$group" -o tsv) == false ]] || return 1
    install -d -m 700 "$out/evidence"
    jq -n --arg checked "$(date -u +%FT%TZ)" '{resource_group_exists:false,checked_at:$checked}' \
        > "$out/evidence/cleanup.json"
    echo "Azure confirmed that $group was deleted."
}

finish() {
    local status=$?
    trap - EXIT
    if ! cleanup; then
        echo "Cleanup was not verified. Retry: infra/azure/demo.sh cleanup with run ID $run_id." >&2
        exit 1
    fi
    exit "$status"
}

prepare() {
    [[ ${OLIST_CREDITS_VERIFIED:-} == yes ]] || {
        echo 'Verify current student credit in Azure Portal and set OLIST_CREDITS_VERIFIED=yes.' >&2
        exit 1
    }
    : "${OLIST_OPERATOR_OBJECT_ID:?Set the operator Entra object ID}"
    : "${OLIST_BUDGET_EMAIL:?Set the budget notification email}"
    [[ "$OLIST_OPERATOR_OBJECT_ID" =~ ^[a-fA-F0-9-]{36}$ ]]
    [[ "$OLIST_BUDGET_EMAIL" == *@* ]]
    install -d -m 700 "$out/evidence" "$out/private"
    preflight "$out/evidence/retail-estimate.json" | tee "$out/private/preflight.log"
    local total
    total=$(jq -r '.planning_total' "$out/evidence/retail-estimate.json")
    jq -en --arg total "$total" '$total|tonumber <= 15' >/dev/null || {
        echo 'Estimated Azure cost exceeds US$15. Stop and seek approval.' >&2
        exit 1
    }
    [[ $(az group exists --subscription "$subscription" --name "$group" -o tsv) == false ]] || {
        echo "Choose a new run ID. $group already exists." >&2
        exit 1
    }
    trap finish EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    az group create --subscription "$subscription" --name "$group" --location "$location" \
        --tags "project=$project" "run=$run_id" -o none
    local start end
    read -r start end < <(python3 - <<'PY'
from datetime import UTC, datetime, timedelta
start = datetime.now(UTC).date().replace(day=1)
end = (start + timedelta(days=32)).replace(day=1)
print(start.isoformat(), end.isoformat())
PY
    )
    # If Cost Management declines the budget, stop before billable resources.
    az deployment group create --subscription "$subscription" --resource-group "$group" \
        --name "olist-budget" --template-file "$root/infra/azure/budget.bicep" \
        --parameters "alertEmail=$OLIST_BUDGET_EMAIL" "startDate=${start}T00:00:00Z" \
                     "endDate=${end}T00:00:00Z" --output none
}

deployment_evidence() {
    az deployment group show --subscription "$subscription" --resource-group "$group" \
        --name olist-demo --query 'properties.{state:provisioningState,utc:timestamp}' -o json \
        > "$out/evidence/deployment.json"
    az resource list --subscription "$subscription" --resource-group "$group" \
        --query '[].{type:type,location:location}' -o json > "$out/evidence/resource-types.json"
}

blob_list() {
    local storage=$1 container=$2 prefix=$3
    az storage blob list --subscription "$subscription" --auth-mode login --account-name "$storage" \
        --container-name "$container" --prefix "$prefix" --query 'length(@)' -o tsv
}

wait_for_storage_role() {
    local storage=$1 container=$2
    for attempt in {1..20}; do
        if blob_list "$storage" "$container" "" >/dev/null 2>"$out/private/storage-role.log"; then
            return 0
        fi
        sleep 10
    done
    cat "$out/private/storage-role.log" >&2
    return 1
}

run_full() {
    local managed_postgres=true
    if [[ "$action" == run-vm ]]; then
        managed_postgres=false
        mode=vm
    else
        mode=full
    fi
    local revision=${OLIST_REVISION:-$(git -C "$root" rev-parse HEAD)}
    [[ "$revision" =~ ^[0-9a-f]{40}$ ]]
    local public_code_url="https://codeload.github.com/aabb00dd/ecommerce-customer-sales-dashboard/tar.gz/$revision"
    curl -fsSLI --max-time 25 "$public_code_url" >/dev/null || {
        echo 'Push the selected revision to the public repository first.' >&2
        exit 1
    }
    prepare
    ssh-keygen -q -t ed25519 -N '' -f "$out/private/deployment-key"
    local parameters
    parameters=(
        "runId=$run_id" "location=$location" "vmSize=$vm_size" "postgresSku=$postgres_sku"
        "managedPostgres=$managed_postgres"
        "operatorPrincipalId=$OLIST_OPERATOR_OBJECT_ID"
        "operatorPrincipalType=${OLIST_OPERATOR_PRINCIPAL_TYPE:-User}"
        "sshPublicKey=$(cat "$out/private/deployment-key.pub")"
    )
    rm "$out/private/deployment-key" "$out/private/deployment-key.pub"
    az deployment group validate --subscription "$subscription" --resource-group "$group" \
        --template-file "$root/infra/azure/demo.bicep" --parameters "${parameters[@]}" --output none
    az deployment group create --subscription "$subscription" --resource-group "$group" \
        --name olist-demo --template-file "$root/infra/azure/demo.bicep" --parameters "${parameters[@]}" \
        --query properties.outputs -o json > "$out/private/outputs.json"
    deployment_evidence

    local vm storage host database client login
    read -r vm storage host database client login < <(
        jq -r '[.vmName.value,.storageName.value,.postgresHost.value,.postgresDatabase.value,.workerClientId.value,.workerLogin.value] | @tsv' \
            "$out/private/outputs.json"
    )
    wait_for_storage_role "$storage" olist-evidence
    timeout 90m "${OLIST_AZ_BIN:-az}" vm run-command invoke --subscription "$subscription" \
        --resource-group "$group" --name "$vm" --command-id RunShellScript \
        --scripts "@$root/infra/azure/run-worker.sh" \
        --parameters "$revision" "$storage" "$host" "$database" "$client" "$login" \
        -o json > "$out/private/run-command.json" || true
    local file
    for file in worker-status.txt started-utc.txt release-manifest.json revision.txt pipeline-checks.jsonl \
        kpi-reconciliation.json postgres-run-history.json postgres-server-version.txt adls-transfers.txt; do
        az storage blob download --subscription "$subscription" --auth-mode login --account-name "$storage" \
            --container-name olist-evidence --name "$file" --file "$out/evidence/$file" --output none || true
    done
    if ! grep -q 'OLIST_DEMO_SUCCEEDED' "$out/private/run-command.json"; then
        install -d -m 700 "$out/private/worker"
        az storage blob download-batch --subscription "$subscription" --auth-mode login --account-name "$storage" \
            --source olist-evidence --destination "$out/private/worker" --output none || true
        echo 'The worker did not report success. Private diagnostics were collected before cleanup.' >&2
        return 1
    fi
    grep -Eq 'exit=0$' "$out/evidence/worker-status.txt"
    jq -e '.differences == {}' "$out/evidence/kpi-reconciliation.json" >/dev/null
    local release count
    release=$(jq -er '.release' "$out/evidence/release-manifest.json")
    count=$(blob_list "$storage" olist-gold "exports/$release/")
    [[ "$count" == 11 ]]
    az storage blob download --subscription "$subscription" --auth-mode login --account-name "$storage" \
        --container-name olist-gold --name "exports/$release/_READY.json" --file "$out/private/remote-manifest.json" --output none
    cmp "$out/private/remote-manifest.json" "$out/evidence/release-manifest.json"
    jq -n --argjson count "$count" '{gold_files_including_manifest:$count,verified:true}' \
        > "$out/evidence/adls-inventory.json"
    echo 'Azure execution, dbt, replay, KPI reconciliation and Gold upload verified.'
}

upload_folder() {
    local storage=$1 container=$2 path=$3 prefix=$4
    az storage blob upload-batch --subscription "$subscription" --auth-mode login --account-name "$storage" \
        --destination "$container" --source "$path" --destination-path "$prefix" \
        --overwrite false --no-progress --output none
}

run_storage() {
    : "${OLIST_GOLD_EXPORT_DIR:?Point to a verified local Parquet release directory}"
    local lake=${OLIST_LOCAL_LAKE:-"$root/data/lake"}
    local release expected
    release=$(jq -er '.release' "$OLIST_GOLD_EXPORT_DIR/_READY.json")
    [[ "$release" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{8}T[0-9]{12}Z$ ]]
    expected=$(jq '.tables|length' "$OLIST_GOLD_EXPORT_DIR/_READY.json")
    [[ "$expected" == 10 && -d "$lake/bronze" && -d "$lake/silver" ]]
    mode=storage
    prepare
    local storage
    storage="olist$(printf '%s' "$subscription:$run_id" | sha256sum | cut -c1-16)"
    az deployment group create --subscription "$subscription" --resource-group "$group" \
        --name olist-demo --template-file "$root/infra/azure/storage.bicep" \
        --parameters "storageName=$storage" "location=$location" "createDemoContainers=true" \
            "operatorPrincipalId=$OLIST_OPERATOR_OBJECT_ID" "operatorCanUpload=true" \
            "operatorPrincipalType=${OLIST_OPERATOR_PRINCIPAL_TYPE:-User}" -o none
    deployment_evidence
    wait_for_storage_role "$storage" olist
    upload_folder "$storage" olist "$lake/bronze" bronze
    upload_folder "$storage" olist "$lake/silver" silver
    az storage blob upload-batch --subscription "$subscription" --auth-mode login --account-name "$storage" \
        --destination olist-gold --source "$OLIST_GOLD_EXPORT_DIR" --destination-path "exports/$release" \
        --pattern '*.parquet' --overwrite false --no-progress --output none
    az storage blob upload --subscription "$subscription" --auth-mode login --account-name "$storage" \
        --container-name olist-gold --name "exports/$release/_READY.json" --file "$OLIST_GOLD_EXPORT_DIR/_READY.json" \
        --overwrite false --no-progress --output none
    local bronze silver gold
    bronze=$(blob_list "$storage" olist bronze/)
    silver=$(blob_list "$storage" olist silver/)
    gold=$(blob_list "$storage" olist-gold "exports/$release/")
    [[ "$bronze" -gt 0 && "$silver" -gt 0 && "$gold" == 11 ]]
    jq -n --argjson bronze "$bronze" --argjson silver "$silver" --argjson gold "$gold" \
        '{bronze_files:$bronze,silver_files:$silver,gold_files_including_manifest:$gold,source:"locally computed pipeline"}' \
        > "$out/evidence/adls-inventory.json"
    cp "$OLIST_GOLD_EXPORT_DIR/_READY.json" "$out/evidence/release-manifest.json"
    echo 'Azure Storage provisioning and Bronze, Silver and Gold upload verified.'
}

case "$action" in
    preflight) preflight ;;
    run|run-vm) run_full ;;
    storage-only) run_storage ;;
    cleanup) cleanup ;;
    *) echo 'Usage: demo.sh preflight [full|vm|storage] | run | run-vm | storage-only | cleanup' >&2; exit 2 ;;
esac
