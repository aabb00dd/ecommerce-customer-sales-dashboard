# Olist Azure demo results

The deployment used a temporary resource group in Spain Central, a Standard D2s v4 Linux VM, and Azure Data Lake Storage Gen2. Bicep provisioned the network, VM, managed identity, scoped storage roles and resource-group budget. Azure reported that the deployment succeeded on 28 December 2026. [Deployment receipt](cloud-evidence/final-run/deployment.json) · [Resource inventory](cloud-evidence/final-run/resource-types.json) · [Reproduction and architecture](azure-fabric.md)

## Pipeline and data verification

The VM ran the existing Docker, PySpark and dbt pipeline against PostgreSQL 16.16 in 7 minutes and 33 seconds. The initial batch and a 100-payment replay both published. Repeating the replay returned `skipped`. Each dbt build passed 73 data tests and built 11 tables, with zero warnings and errors. The source-to-target reconciliation found zero differences, and all 14 reconciliation metrics and ten table counts also matched the existing local Gold release. [Azure activity log](cloud-evidence/final-run/activity-log.json) · [Worker receipt](cloud-evidence/final-run/worker-summary.json) · [Local Gold comparison](cloud-evidence/final-run/local-gold-check.json)

| Delivered result | Verified value |
|---|---:|
| Marketplace orders | 99,441 |
| Delivered orders | 96,478 |
| Delivered line items | 110,197 |
| Delivered revenue, including freight | R$15,419,773.75 |
| On-time delivery among eligible orders | 93.2269% |

AzCopy reported zero failed transfers across nine source CSV files, 12 Bronze files, 56 Silver files, and ten Gold Parquet files plus the release manifest. The worker listed the exact Gold filenames in ADLS and downloaded `_READY.json` to verify that it matched the exported manifest byte for byte. [Transfer totals and verified file list](cloud-evidence/final-run/worker-summary.json)

## Security and cost

Azure verified the VM's user-assigned managed identity, an inbound deny rule, and container-scoped Blob Data Contributor access. Gen2 storage required HTTPS with TLS 1.2 or newer and disabled anonymous access and shared keys. The student spending limit stayed enabled. The resource-group budget used actual-spend thresholds of 50%, 80%, and 100% of 10 billing-currency units. [VM](cloud-evidence/final-run/vm-instance.json) · [Network](cloud-evidence/final-run/network-ingress.json) · [Storage configuration](cloud-evidence/final-run/storage-security.json) · [Storage roles](cloud-evidence/final-run/storage-roles.json) · [Budget](cloud-evidence/final-run/budget-arm.json)

The two-hour Spain Central VM estimate was **US$1.73**, including the US$1.50 allowance. After cleanup, Azure Cost Management still reported **SEK 0.29** in pre-tax charges across the demo groups. At the time of the query, Azure had posted no cost record for the final run. [Retail estimate](cloud-evidence/final-run/retail-estimate.json) · [Billing query](cloud-evidence/final-run/billed-cost-summary.json)

The controller initiated cleanup after verification. Azure confirmed deletion on 28 December 2026 at 21:05:51 UTC. The final checks returned zero demo resource groups and zero tagged resources, and confirmed the Azure for Students spending limit was still on. [Cleanup verification](cloud-evidence/final-run/cleanup-verification.json) · [Subscription status](cloud-evidence/final-run/student-subscription.json)

## Scope and limitations

Both Flexible Server sizes returned regional allocation errors in Spain Central. The verified Azure run used PostgreSQL 16 on the VM's Docker network and Azure CLI authentication. The separate storage-only profile and the manual GitHub Actions OIDC workflow were unverified end to end. Microsoft Fabric returned `UserNotLicensed`, so Fabric execution was skipped. The workspace could not capture Azure Portal screenshots. The evidence files contain Azure API results and run receipts with account identifiers removed. [Earlier attempts and teardown checks](cloud-evidence/initial-attempts.json) · [Manual workflow](../.github/workflows/azure-demo.yml)

## CV

- Provisioned a temporary Azure data platform with Bicep, ADLS Gen2, managed identity, container-scoped RBAC and a Linux VM in Spain Central.
- Ran PySpark, PostgreSQL and dbt on Azure for 99,441 marketplace orders. Reconciled R$15.42 million in delivered revenue, passed 84 dbt build checks per batch, and verified idempotent replay.
- Published and verified ten Gold Parquet tables in ADLS Gen2. Automated pricing and quota checks, budget alerts, release verification and resource-group teardown.

## LinkedIn

I deployed my Olist data engineering pipeline on a temporary Azure VM using Bicep and ADLS Gen2. The cloud run processed 99,441 orders, reconciled R$15.42 million in delivered revenue, and verified incremental replay and ten Gold data tables. I included deployment receipts, budget checks and cleanup verification in the project repository.

## Portfolio website

This Olist project shows how to move a Dockerized PySpark, PostgreSQL and dbt pipeline into Azure for a short verification run. Bicep deploys the VM and storage, managed identity authorizes the worker, and the worker validates data quality, incremental processing, business KPIs and the published Gold release. The repository includes the architecture, runbook, pricing estimate and redacted Azure evidence for the 99,441-order demonstration.

**Skills demonstrated** include Azure Resource Manager and Bicep, Azure VM Run Command, ADLS Gen2 and AzCopy, Microsoft Entra managed identity, scoped Azure RBAC, network ingress controls, Azure retail pricing and budgets, Docker, PySpark, PostgreSQL, dbt, and reproducible deployment and teardown.
