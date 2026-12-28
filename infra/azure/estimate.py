"""Estimate one four-hour Azure demo using public regional retail meters."""

import argparse
import json
from decimal import Decimal
from time import sleep
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

METERS = {
    "postgres_storage": (
        "productName eq 'Azure Database for PostgreSQL Flex Server Storage' and meterName eq 'Storage Data Stored'",
        "1 GB/Month",
    ),
    "os_disk": (
        "productName eq 'Standard SSD Managed Disks' and meterName eq 'E4 LRS Disk'",
        "1/Month",
    ),
    "adls": (
        "productName eq 'Azure Data Lake Storage Gen2 Hierarchical Namespace' and meterName eq 'Hot LRS Data Stored'",
        "1 GB/Month",
    ),
    "ipv4": (
        "productName eq 'IP Addresses' and meterName eq 'Standard IPv4 Static Public IP'",
        "1 Hour",
    ),
}


def prices(region: str, meter: tuple[str, str]) -> Decimal:
    filter_expression, unit = meter
    query = urlencode(
        {
            "currencyCode": "'USD'",
            "$filter": f"armRegionName eq '{region}' and priceType eq 'Consumption' and ({filter_expression})",
        }
    )
    for attempt in range(3):
        try:
            with urlopen(
                f"https://prices.azure.com/api/retail/prices?{query}", timeout=25
            ) as response:
                payload = json.load(response, parse_float=Decimal)
            break
        except HTTPError as error:
            delay = error.headers.get("Retry-After")
            if error.code not in {429, 503} or attempt == 2:
                raise
            sleep(int(delay) if delay and delay.isdecimal() else 3 * (attempt + 1))
    active = {
        Decimal(row["retailPrice"])
        for row in payload["Items"]
        if row["unitOfMeasure"] == unit
        and row["tierMinimumUnits"] == 0
        and row["currencyCode"] == "USD"
        and "Windows" not in row["productName"]
        and (
            "armSkuName" not in filter_expression
            or row["productName"].startswith("Virtual Machines ")
        )
        and "Low Priority" not in row["meterName"]
        and "Spot" not in row["meterName"]
    }
    if len(active) != 1 or payload.get("NextPageLink"):
        raise ValueError(f"No single public rate for {region}: {filter_expression}")
    return active.pop()


def estimate(
    region: str,
    vm_size: str,
    postgres_sku: str,
    *,
    storage_only: bool,
    postgres_on_vm: bool,
    planned_hours: int,
) -> dict:
    hours = Decimal(planned_hours)
    month_fraction = hours / 730
    quantities = {
        "vm": hours,
        "postgres": hours,
        "postgres_storage": 32 * month_fraction,
        "os_disk": month_fraction,
        "adls": 2 * month_fraction,
        "ipv4": hours,
    }
    postgres_meter = postgres_sku.removeprefix("Standard_").upper()
    meters = (
        {"adls": METERS["adls"]}
        if storage_only
        else {
            "vm": (
                f"serviceName eq 'Virtual Machines' and armSkuName eq '{vm_size}'",
                "1 Hour",
            ),
            "postgres": (
                "productName eq 'Azure Database for PostgreSQL Flexible Server Burstable BS Series Compute'"
                f" and meterName eq '{postgres_meter}'",
                "1 Hour",
            ),
            **METERS,
        }
    )
    if postgres_on_vm:
        meters.pop("postgres")
        meters.pop("postgres_storage")
    rates = {name: prices(region, spec) for name, spec in meters.items()}
    charges = {name: rates[name] * quantities[name] for name in rates}
    allowance = Decimal("1.50")
    return {
        "region": region,
        "profile": "storage-only" if storage_only else vm_size,
        "postgres_sku": None if storage_only or postgres_on_vm else postgres_sku,
        "postgres_on_vm": postgres_on_vm,
        "planned_hours": int(hours),
        "currency": "USD",
        "unit_rates": rates,
        "prorated_charges": charges,
        "core_cost": sum(charges.values()),
        "transaction_dns_backup_egress_allowance": allowance,
        "planning_total": (sum(charges.values()) + allowance).quantize(Decimal("0.01")),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--location", default="eastus")
    parser.add_argument(
        "--vm-size",
        default="Standard_B2s",
        choices=[
            "Standard_B2s",
            "Standard_B2als_v2",
            "Standard_B2as_v2",
            "Standard_B2s_v2",
            "Standard_D2as_v5",
            "Standard_D2as_v4",
            "Standard_D2s_v4",
            "Standard_D2_v4",
        ],
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--storage-only", action="store_true")
    modes.add_argument("--postgres-on-vm", action="store_true")
    parser.add_argument(
        "--postgres-sku",
        default="Standard_B1ms",
        choices=["Standard_B1ms", "Standard_B2s"],
    )
    parser.add_argument(
        "--hours", type=int, default=4, choices=range(1, 25), metavar="1–24"
    )
    args = parser.parse_args()
    if not args.location.isalnum():
        parser.error("Use an Azure region name such as eastus")
    print(
        json.dumps(
            estimate(
                args.location,
                args.vm_size,
                args.postgres_sku,
                storage_only=args.storage_only,
                postgres_on_vm=args.postgres_on_vm,
                planned_hours=args.hours,
            ),
            indent=2,
            default=str,
        )
    )


if __name__ == "__main__":
    main()
