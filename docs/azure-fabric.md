# Azure and Microsoft Fabric deployment guide

The Azure demo runs the same container, PySpark and dbt pipeline as the local project. Bicep creates an ADLS Gen2 account and a short-lived Linux VM. The managed profile provisions a private Azure Database for PostgreSQL Flexible Server. The VM profile hosts PostgreSQL on a dedicated Docker network. A storage-only profile uploads an existing local Bronze, Silver and Gold release. See the [managed cloud deployment record](managed-cloud-results.md) for the owner-confirmed deployments and the scope of the available evidence.

```mermaid
flowchart LR
    Operator["Azure CLI or manual GitHub Actions OIDC"] --> Cost["Student offer, credit, price and quota checks"]
    Cost --> Budget["Dedicated resource group and budget alerts"]
    Budget --> VM["Temporary Linux VM / Azure Run Command"]
    VM --> Source["Original Olist CSVs"]
    Source --> Spark["Existing Docker pipeline / PySpark"]
    Spark --> PG["PostgreSQL and dbt"]
    PG --> Managed["Managed profile / private Flexible Server"]
    PG --> VMPG["VM profile / PostgreSQL on the VM's Docker network"]
    PG --> Export["Reconciled Gold Parquet release"]
    Spark --> Lake["ADLS Gen2 / Bronze and Silver"]
    Export --> Gold["ADLS Gen2 / Gold and release marker"]
    Gold -. Lakehouse synchronization .-> Fabric["Microsoft Fabric shortcut, notebook and Delta Lakehouse"]
    Fabric -.-> BI["SQL analytics endpoint / Power BI"]
    VM --> Evidence["Scoped, redacted verification evidence"]
    Gold --> Evidence
    Evidence --> Cleanup["Delete and verify the demo resource group"]
```

## Cost and security

The subscription must have an active Azure for Students spending limit. Check the current credit in **Azure Portal → Education → Overview**, and use a region allowed by the subscription. The preflight checks regional and VM-family quota, public retail prices, and the selected estimate ceiling. The ARM preflight validates the infrastructure before billable resources are created.

The four-hour Spain Central estimate for a D2s v4 VM and B1ms Flexible Server was:

| Component | Estimated USD |
|---|---:|
| Linux D2s v4 VM at US$0.107/hour | 0.428 |
| PostgreSQL B1ms compute at US$0.0199/hour | 0.080 |
| 32 GB PostgreSQL storage, Standard SSD VM disk, 2 GB ADLS | 0.037 |
| Standard IPv4 | 0.020 |
| Allowance for transactions, DNS, backup and egress | 1.500 |
| **Planning total** | **2.06** |

At four hours, the Spain Central B2s managed profile was estimated at US$2.30. The two-hour VM profile was estimated at US$1.73, including US$0.23 in core resource charges and a US$1.50 allowance. The estimates use the Azure Retail Prices API and exclude trial and free credits. Confirm current rates and your credit balance with the preflight and portal. Longer runtimes and egress can increase charges. The resource-group budget sends actual-spend alerts at 50%, 80%, and 100% of 10 billing-currency units. Azure budgets report spending and can lag. [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) · [Azure budget behavior](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)

A VM can build the repository's existing image from its exact public Git revision and run it without an image registry or a permanent service. Container Apps Jobs can cost less when their consumption grant, an accessible registry image, and suitable networking are available. The subscription's Container Apps provider was unregistered during the demo. The VM demo uses Standard LRS storage and has no paid log workspace. The VM's public IPv4 provides outbound access for dependencies, and its network security group denies inbound connections. The VM profile uses PostgreSQL on a dedicated Docker network with SCRAM authentication and no published database port. The optional managed profile configures a single PostgreSQL Flexible Server with a delegated private subnet, private DNS, TLS hostname verification, and short-lived Microsoft Entra tokens. The worker identity has Blob Data Contributor at the demo-container scopes. The operator gets read access to Gold and evidence in the VM mode. ADLS exposes an HTTPS endpoint with Entra authorization and disables anonymous and shared-key access.

## Run the Azure demo

Run the following from the repository root in an authenticated Azure CLI shell with Bicep, Python 3, jq and OpenSSH. For a first run, verify the subscription supports both the resource-group budget and role assignment creation. The first deployment can require registration of the Compute, Network, Storage, Managed Identity, and PostgreSQL resource providers. Use a unique short run ID.

To compile the templates locally without provisioning resources, run `az bicep build --file infra/azure/demo.bicep --stdout > /dev/null` and `az bicep build --file infra/azure/budget.bicep --stdout > /dev/null`. The demo template includes the storage and PostgreSQL administrator modules.

```bash
az login --use-device-code
az account set --subscription "Azure for Students"
export OLIST_SUBSCRIPTION_ID="$(az account show --query id -o tsv)"
export OLIST_OPERATOR_OBJECT_ID="$(az ad signed-in-user show --query id -o tsv)"
export OLIST_BUDGET_EMAIL="$(az account show --query user.name -o tsv)"
export OLIST_LOCATION=spaincentral OLIST_VM_SIZE=Standard_D2s_v4
export OLIST_DEMO_HOURS=2 OLIST_MAX_ESTIMATED_USD=1.80
export OLIST_RUN_ID="olist$(python3 -c 'import secrets; print(secrets.token_hex(4))')"
bash infra/azure/demo.sh preflight vm
# Review the estimate and check that the portal balance covers it.
export OLIST_CREDITS_VERIFIED=yes
bash infra/azure/demo.sh run-vm
```

In the VM profile, PostgreSQL 16 runs on the same VM as the processing container. The database uses SCRAM with a run-specific random password. The Docker network has no published PostgreSQL port and disappears with the VM.

For managed PostgreSQL, choose a fresh run ID and run `bash infra/azure/demo.sh preflight full` followed by `bash infra/azure/demo.sh run`. Select a region with Flexible Server capacity. The Bicep profile defaults to PostgreSQL 16 on B1ms with 32 GiB of storage, private network access and Microsoft Entra authentication. Set `OLIST_POSTGRES_SKU=Standard_B2s` before preflight to check the alternate size. The [historical run record](cloud-evidence/initial-attempts.json) retains the Spain Central allocation failures.

The runner creates a new, tagged resource group and a budget before it validates and deploys the remaining resources. It rejects a pre-existing group with the same name. The VM fetches the published Git revision and the original nine-file Kaggle snapshot, validates the dataset SHA-256, builds the existing image, and runs an initial batch plus a 100-payment-key replay and idempotence check. The worker records dbt results, independently reconciles the KPIs, writes Parquet to ADLS, and publishes the Gold manifest after the tables. It checks all ten object names, downloads the uploaded manifest for a byte-for-byte comparison, and passes a compact verification receipt to the controller through Azure Run Command. VM profiles need Azure management access on the controller. The worker uses Microsoft Entra authentication for ADLS.

The demo saves the verification summary before cleanup. Inspect `cloud-output/<run-id>/evidence/` before publishing results. The ignored `private/` folder holds controller diagnostics with identifiers. The worker keeps detailed run logs in the private evidence container during the run. The controller deletes the entire temporary group when the run finishes or fails. After an interrupted run, use the same subscription and run label to verify deletion:

```bash
bash infra/azure/demo.sh cleanup
```

Cleanup only deletes a group named for the given run that also carries both expected project and run tags. A deleted group is checked through the Azure management API.

## Storage-only run

Create a local full Gold release with the existing pipeline and exporter. With the Azure CLI settings above, use a fresh run ID and point to the existing artifacts:

```bash
export OLIST_GOLD_EXPORT_DIR="$(python -m olist_pipeline.export)"
export OLIST_LOCAL_LAKE=data/lake
bash infra/azure/demo.sh preflight storage
bash infra/azure/demo.sh storage-only
```

This mode checks the Bicep deployment, Entra-based uploads, Bronze/Silver listings and the Gold release inventory. The input data and dbt results come from the local pipeline. The storage account is deleted after evidence is saved. The live demonstration verified these stages with the VM profile.

## On-demand CI deployment

The [manual Azure workflow](../.github/workflows/azure-demo.yml) accepts dispatches from `main` when the repository owner configures workload identity. In GitHub, create an `azure-demo` environment and restrict its deployment branches to `main` before granting the credential. In Microsoft Entra, add a federated credential with issuer `https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange`, and subject `repo:aabb00dd/ecommerce-customer-sales-dashboard:environment:azure-demo`.

Set the environment variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, and `AZURE_OPERATOR_OBJECT_ID` in GitHub. The operator ID is the enterprise application service-principal object ID. Store the notification address as `AZURE_BUDGET_EMAIL` in environment secrets. Grant the identity its deployment, budget, and scoped Blob role-assignment permissions in the demo subscription. Use a short-lived grant and revoke it after the demonstration. Select the VM or managed database profile and dispatch the workflow after verifying the regional estimate and credit. It uploads verification summaries and runs a guarded cleanup step even if execution fails.

## Lakehouse synchronization

Use a Fabric workspace on an existing authorized capacity or an eligible free trial. Export a completed PostgreSQL Gold release and keep its ADLS source accessible for the duration of synchronization. The automated Azure demo cleans up immediately, so this step needs a separately available Gold export. Upload the ten Gold Parquet files under `exports/<release-id>/` in a Gold-only container, then upload `_READY.json` last.

```bash
docker compose run --rm pipeline python -m olist_pipeline.export
```

1. Use a workspace and Lakehouse on the authorized capacity. Give the Fabric connection identity Storage Blob Data Reader on the Gold container. Create an ADLS Gen2 shortcut at `Files/olist_exports` pointing to its `exports` directory.
2. Build the importable notebook with `python infra/fabric/build_notebook.py cloud-output/publish_lakehouse.ipynb`. Import it and attach the destination Lakehouse. Confirm the first cell is marked as a parameter cell.
3. Add a Notebook activity in a manually triggered Fabric Data Pipeline and pass `release_id` and `shortcut_root`. Run it once, review the notebook output, then wait for SQL endpoint synchronization. The notebook verifies manifest row counts, saves Delta tables, and records the completed release in `olist_release`.
4. Run [verify_lakehouse.sql](../infra/fabric/verify_lakehouse.sql) at the SQL analytics endpoint. Compare table counts against the Gold manifest and compare the KPIs against the PostgreSQL release. Use the endpoint from a copy of the Power BI project for a refresh check. Collect read-only evidence before deleting the project Lakehouse, pipeline and shortcut. Remove the temporary Azure resource group after verification.

The project owner confirmed successful Fabric pipeline runs and SQL queries for Olist. The [managed cloud deployment record](managed-cloud-results.md) describes the evidence available for those runs. The [historical Azure VM run](azure-demo-results.md#scope-and-limitations) retains the earlier licensing response.
