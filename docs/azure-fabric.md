# Azure and Microsoft Fabric deployment

The supported design uses an Azure worker to run the same Python, PySpark and dbt pipeline against PostgreSQL. ADLS Gen2 stores the archived lake files and release exports. Fabric reads a completed export and writes managed Lakehouse Delta tables for BI. This path keeps a single implementation of the business transformations. Azure resources and a Fabric workspace were unavailable for deployment in the verification environment.

## Storage and PostgreSQL

1. Create a resource group and deploy [storage.bicep](../infra/azure/storage.bicep). Allow the worker's managed identity **Storage Blob Data Contributor** on the Olist container and the Fabric connection identity **Storage Blob Data Reader**. Use a private endpoint and supported Fabric network connectivity where the workspace requires private networking. The template creates an identity-only container and leaves network integration to the resource group design.
2. Provision PostgreSQL Flexible Server on a private network for a long-running deployment. Enable backups and create the pipeline owner database. For short demos, keep PostgreSQL in Compose and export a release to Fabric without provisioning Azure PostgreSQL. Outside local development set `PGSSLMODE=verify-full` and provision the trusted database CA. Use Key Vault-backed secrets or refreshable Entra access tokens and keep application settings out of images.
3. Run the pipeline container on an Azure VM or Container Apps Job with a persistent POSIX volume for the lake, inbox and checkpoint artifacts. Use mapped paths or CLI `--lake` and `--inbox`. Keep checkpoints in PostgreSQL and on storage that survives worker retries. Schedule a single job at 06:00 UTC with the same `run-inbox` command, or run the provided Airflow DAG in an Airflow deployment. Store container images with your approved registry. The Java runtime in the image executes PySpark; dbt connects over PostgreSQL using the same tested profile.

```sh
az deployment group create --resource-group "$OLIST_RESOURCE_GROUP" \
  --template-file infra/azure/storage.bicep \
  --parameters storageName="$OLIST_STORAGE_ACCOUNT" workerPrincipalId="$OLIST_WORKER_OBJECT_ID"
```

Upload Bronze and Silver directories under `bronze/` and `silver/` using Azure CLI or AzCopy with Entra authentication. Archive manifests along with Parquet paths. Give access to raw review text only to authorized engineering users. Configure retention, soft delete and lifecycle rules for your required recovery window.

## Lakehouse synchronization

1. After a successful PostgreSQL publish, run `python -m olist_pipeline.export`. The exporter reads a consistent Gold snapshot and writes ten Parquet files plus `_READY.json` in an immutable release directory.
2. Upload Parquet objects to `exports/<release>/` first. Upload `_READY.json` last so Fabric can discover only complete releases.

```sh
release_path=$(python -m olist_pipeline.export)
release_id=$(basename "$release_path")
az storage blob upload-batch --account-name "$OLIST_STORAGE_ACCOUNT" --auth-mode login \
  --destination olist --destination-path "exports/$release_id" --source "$release_path" \
  --pattern '*.parquet'
az storage blob upload --account-name "$OLIST_STORAGE_ACCOUNT" --auth-mode login \
  --container-name olist --name "exports/$release_id/_READY.json" --file "$release_path/_READY.json"
```

3. In a Fabric workspace with a trial or paid capacity, create a Lakehouse and an ADLS Gen2 shortcut at `Files/olist_exports` pointing to the container's `exports` directory. Add a Notebook and attach the Lakehouse as default. Copy the two sections of [publish_lakehouse.py](../infra/fabric/publish_lakehouse.py) into separate cells. Mark the first as parameters. Set `release_id` from the worker or the manually uploaded release folder name.
4. Add a Fabric Data Pipeline Notebook activity, pass the release ID as a base parameter at each invocation and configure retries. Serialize Lakehouse publishes. The notebook verifies every expected table's row count, writes managed Delta tables, then records the current release in `olist_release`. Individual Delta table writes commit separately. Trigger downstream refresh only after the activity succeeds and the SQL endpoint reflects the release. Retry a failed release with the same ID.
5. Connect Power BI to the Lakehouse SQL analytics endpoint and replace the connection parameters as described in the [Power BI guide](../powerbi/README.md). Grant report readers access to the Gold Lakehouse or semantic model only. Keep Fabric connection identities, PostgreSQL roles and BI readers separate.

## Cost envelope

The local Compose demo has no cloud service bill. A short Fabric trial can cover the Spark copy and semantic model demonstration where trial capacity is available. Keeping PostgreSQL local and uploading only Gold minimizes cloud infrastructure.

As a sizing example, East US public retail rates at verification were about $0.021 per GB-month for Hot LRS ADLS, $0.042 per hour for a Linux B2s VM and $0.017 per hour for PostgreSQL B1ms compute. At those rates, storing 2 GB for one month costs about $0.04 before transactions and egress. Twenty hours each of VM and PostgreSQL compute cost about $1.17 before their disks, backups and network charges. These are illustrative retail components. Size compute to your workload and check the currently applicable rates. [Azure Retail Prices API](https://learn.microsoft.com/en-us/rest/api/cost-management/retail-prices/azure-retail-prices)

Paid Fabric capacity, OneLake storage and Power BI licensing are additional. Estimate Fabric by choosing the smallest capacity that can complete the copy within the demo window and multiplying its current regional hourly price by the active hours. Set a budget and pause eligible capacity outside the demonstration. [Microsoft Fabric pricing](https://azure.microsoft.com/en-us/pricing/details/microsoft-fabric/)
