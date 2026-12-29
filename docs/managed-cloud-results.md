# Olist managed cloud deployments

The project owner confirmed successful Olist deployments with Microsoft Fabric and Azure Database for PostgreSQL Flexible Server. The later deployments are recorded here separately from the independently verified Azure VM demonstration.

| Service | Owner-confirmed deployment and results | Evidence limits |
|---|---|---|
| Microsoft Fabric | Olist ran on Fabric. Pipeline executions and SQL queries succeeded. | Workspace items, the SQL surface, run IDs, datasets, row counts and KPI outputs could not be established from retained records. Screenshots and original execution logs were unavailable. |
| Azure Database for PostgreSQL Flexible Server | The managed PostgreSQL service was successfully deployed and used for Olist. | The region, pricing tier or SKU, PostgreSQL version, networking, authentication and specific connectivity, SQL or dbt checks could not be established from retained records. |

The evidence search covered the Azure subscription accessible through the original demo account. It showed the earlier allocation failures in Spain Central. No record from that account established the later Flexible Server settings. The owner confirmed the later Fabric results directly. [Earlier Azure attempts](cloud-evidence/initial-attempts.json)

## Reproducible implementation

The repository's **managed database profile** configures Azure Database for PostgreSQL Flexible Server with a delegated private subnet, private DNS and Microsoft Entra authentication. Its defaults are PostgreSQL 16, B1ms and 32 GiB of storage. Those are template settings for reproduction. [Bicep template](../infra/azure/demo.bicep) · [Deployment guide](azure-fabric.md)

The checked-in **Fabric workflow** uses an ADLS Gen2 shortcut, a notebook that verifies the Gold manifest and publishes Delta tables to a Lakehouse, and a SQL analytics verification script. These components document a reproducible path. The owner-confirmed runs establish Fabric pipeline execution and SQL querying at the scope described above. [Lakehouse synchronization](azure-fabric.md#lakehouse-synchronization) · [Notebook source](../infra/fabric/publish_lakehouse.py) · [SQL checks](../infra/fabric/verify_lakehouse.sql)

## Independently verified benchmark

The earlier temporary **Azure VM and ADLS Gen2 run** reconciled 99,441 orders and R$15,419,773.75 in delivered revenue. Both dbt builds passed 73 data tests, and AzCopy and Azure Run Command captured evidence for ten Gold Parquet tables and their release manifest. These figures come from the VM run. [Azure VM deployment record](azure-demo-results.md) · [Worker receipt](cloud-evidence/final-run/worker-summary.json)
