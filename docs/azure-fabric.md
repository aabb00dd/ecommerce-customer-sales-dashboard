# Temporary Azure and Microsoft Fabric demonstration

The Azure demo runs the same container, PySpark, and dbt pipeline as the local project. Bicep creates an identity-authenticated ADLS Gen2 account, a private PostgreSQL Flexible Server, and a short-lived Linux VM. A separate storage-only mode uploads an existing local Bronze, Silver, and Gold release when cloud compute is unavailable. The repository and Power BI project can be reviewed and reproduced locally after Azure resources are deleted.

```mermaid
flowchart LR
    Operator["Azure CLI or manual GitHub Actions OIDC"] --> Cost["Student offer, credit, price and quota checks"]
    Cost --> Budget["Dedicated resource group and budget alerts"]
    Budget --> VM["Temporary Linux VM / Azure Run Command"]
    VM --> Source["Original Olist CSVs"]
    Source --> Spark["Existing Docker pipeline / PySpark"]
    Spark --> PG["Private PostgreSQL Flexible Server / dbt"]
    PG --> Export["Reconciled Gold Parquet release"]
    Spark --> Lake["ADLS Gen2 / Bronze and Silver"]
    Export --> Gold["ADLS Gen2 / Gold and release marker"]
    Gold -. optional free trial .-> Fabric["Fabric shortcut, notebook and Delta Lakehouse"]
    Fabric -.-> BI["SQL analytics endpoint / Power BI"]
    VM --> Evidence["Scoped, redacted verification evidence"]
    Gold --> Evidence
    Evidence --> Cleanup["Delete and verify the demo resource group"]
```

## Cost and security

The subscription must have an active Azure for Students spending limit. Check the current credit in **Azure Portal → Education → Overview**, and use a region allowed by the subscription. The preflight checks regional and VM-family quota plus public retail prices. It refuses to start a deployment above US$15. The ARM preflight validates the infrastructure before billable resources are created.

The four-hour Spain Central estimate for a D2s v4 VM and B1ms Flexible Server was:

| Component | Estimated USD |
|---|---:|
| Linux D2s v4 VM at US$0.107/hour | 0.428 |
| PostgreSQL B1ms compute at US$0.0199/hour | 0.080 |
| 32 GB PostgreSQL storage, Standard SSD VM disk, 2 GB ADLS | 0.037 |
| Standard IPv4 | 0.020 |
| Allowance for transactions, DNS, backup and egress | 1.500 |
| **Planning total** | **2.06** |

The estimate uses the Azure Retail Prices API. Confirm current rates with the preflight. It excludes any trial or free credits and is separate from billing totals. The estimate uses four hours of resource residency; longer runtimes and egress can increase charges. The resource-group budget sends actual-spend alerts at 50%, 80%, and 100% of 10 billing-currency units. Azure budgets report spending and can lag. [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices) · [Azure budget behavior](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets)

A VM can build the repository's existing image from its exact public Git revision and run it without an image registry, a managed Container Apps environment, or a permanent service. Container Apps Jobs can cost less when their consumption grant and suitable networking are available. The VM demo uses Standard LRS storage, a small non-HA PostgreSQL server, and no paid log workspace. The VM's public IPv4 provides outbound access for dependencies. Its network security group denies inbound connections. PostgreSQL uses a delegated private subnet, private DNS, TLS hostname verification, and short-lived Microsoft Entra tokens. The worker identity has Blob Data Contributor at the demo-container scopes. The operator gets read access to Gold and evidence in the VM mode. ADLS exposes an HTTPS endpoint with Entra authorization and disables anonymous and shared-key access.

## Run the Azure demo

Run the following from the repository root in an authenticated Azure CLI shell with Bicep, Python 3, jq and OpenSSH. For a first run, verify the subscription supports both the resource-group budget and role assignment creation. The first deployment can require registration of the Compute, Network, Storage, Managed Identity, and PostgreSQL resource providers. Use a unique short run ID.

```bash
az login --use-device-code
az account set --subscription "Azure for Students"
export OLIST_SUBSCRIPTION_ID="$(az account show --query id -o tsv)"
export OLIST_OPERATOR_OBJECT_ID="$(az ad signed-in-user show --query id -o tsv)"
export OLIST_BUDGET_EMAIL="$(az account show --query user.name -o tsv)"
export OLIST_LOCATION=spaincentral OLIST_VM_SIZE=Standard_D2s_v4
export OLIST_RUN_ID="olist$(date -u +%y%m%d%H%M)"
bash infra/azure/demo.sh preflight full
# Review the estimate and check that the portal balance covers it.
export OLIST_CREDITS_VERIFIED=yes
bash infra/azure/demo.sh run
```

The runner creates a new, tagged resource group and a budget before it validates and deploys the remaining resources. It rejects a pre-existing group with the same name. The VM fetches the published Git revision and the original nine-file Kaggle snapshot, validates the dataset SHA-256, builds the existing image, and runs an initial batch plus a 100-payment-key replay and idempotence check. The worker records dbt results, independently reconciles the KPIs, writes Parquet to ADLS, and publishes the Gold manifest after the tables. The controller checks that the uploaded manifest matches the worker release and that all ten Parquet files are present.

The demo downloads the verification summary before cleanup. Inspect `cloud-output/<run-id>/evidence/` before publishing results. The ignored `private/` folder holds controller diagnostics with identifiers. The worker keeps detailed run logs in the private evidence container during the run. The controller deletes the entire temporary group when the run finishes or fails. After an interrupted run, use the same subscription and run label to verify deletion:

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

This mode validates a real Bicep deployment, Entra-based uploads, Bronze/Silver listings and the Gold release inventory. The input data and dbt results come from the local pipeline. The storage account is deleted after evidence is saved.

## On-demand CI deployment

The [manual Azure workflow](../.github/workflows/azure-demo.yml) can run the same demo when the repository owner configures workload identity. In GitHub, create an `azure-demo` environment and restrict its deployment branches. In Microsoft Entra, add a federated credential with issuer `https://token.actions.githubusercontent.com`, audience `api://AzureADTokenExchange`, and subject `repo:aabb00dd/ecommerce-customer-sales-dashboard:environment:azure-demo`.

Set the environment variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, and `AZURE_OPERATOR_OBJECT_ID` in GitHub. The operator ID is the enterprise application service-principal object ID. Store the notification address as `AZURE_BUDGET_EMAIL` in environment secrets. Grant the identity its deployment, budget, and scoped Blob role-assignment permissions in the demo subscription. Use a short-lived grant and revoke it after the demonstration. Dispatch the workflow manually after verifying the regional estimate and credit. It uploads verification summaries and runs a guarded cleanup step even if execution fails.

## Fabric trial path

Activate a free trial when the account and tenant qualify. Use a dedicated Fabric workspace, and leave the Azure source available only while verifying the shortcut. The automated Azure demonstration cleans up immediately, so use a separate temporary ADLS upload of the local Gold release for this optional step. Upload the ten Gold Parquet files under `exports/<release-id>/` in a Gold-only container, then upload `_READY.json` last.

1. Create a workspace and Lakehouse on a verified free trial. Give the Fabric connection identity Storage Blob Data Reader on the Gold container. Create an ADLS Gen2 shortcut at `Files/olist_exports` pointing to its `exports` directory.
2. Build the importable notebook with `python infra/fabric/build_notebook.py cloud-output/publish_lakehouse.ipynb`. Import it and attach the destination Lakehouse. Confirm the first cell is marked as a parameter cell.
3. Add a Notebook activity in a manually triggered Fabric Data Pipeline and pass `release_id` and `shortcut_root`. Run it once, review the notebook output, then wait for SQL endpoint synchronization. The notebook verifies manifest row counts, saves Delta tables, and records the completed release in `olist_release`.
4. Run [verify_lakehouse.sql](../infra/fabric/verify_lakehouse.sql) at the SQL analytics endpoint. Compare table counts against the Gold manifest and compare the KPIs against the PostgreSQL release. Use the endpoint from a copy of the Power BI project for a refresh check. Collect read-only evidence before deleting the project Lakehouse, pipeline and shortcut. Remove the temporary Azure resource group after verification.

The Fabric API returned `UserNotLicensed` during this demonstration. Free-trial eligibility and the live Fabric pipeline are unverified. The notebook bundle and SQL checks are included for a licensed or trial tenant.
