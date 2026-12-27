"""Check Olist PBIR page wiring and field bindings without opening Power BI."""

import argparse
import json
import re
from collections.abc import Iterator
from functools import cache
from itertools import combinations
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

from jsonschema.validators import validator_for
from referencing import Registry, Resource

MAIN_PAGES = {
    "Executive Overview",
    "Customer Analytics",
    "Logistics and Delivery",
    "Product and Seller Performance",
}
DRILL_FIELDS = {
    "Product Detail": ("Column", "dim_products", "product_key"),
    "Seller Detail": ("Column", "dim_sellers", "seller_key"),
}
SLICERS = {
    ("Column", "dim_date", "date_day"): "Between",
    ("Column", "dim_location", "state"): "Dropdown",
}
RANKINGS = {
    ("Column", "dim_products", "product_category"): 10,
    ("Column", "dim_products", "product_key"): 20,
    ("Column", "dim_sellers", "seller_key"): 20,
}
REVENUE = ("Measure", "Metrics", "Delivered Revenue")
ALL_ORDERS = ("Measure", "Metrics", "All Orders")
ORDER_STATUS = ("Column", "fact_orders", "order_status")
COHORT_REVIEW = ("Measure", "Metrics", "Item Cohort Review Score")
DATE = ("Column", "dim_date", "date_day")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def model_fields(model: Path) -> set[tuple[str, str, str]]:
    bindings = set()
    for path in (model / "definition" / "tables").glob("*.tmdl"):
        source = path.read_text(encoding="utf-8-sig")
        table = re.search(r"^table (.+)$", source, re.MULTILINE).group(1).strip("'")
        for kind, name in re.findall(
            r"^\s+(column|measure)\s+('[^']+'|[^=\n]+?)(?=\s*=|\n)",
            source,
            re.MULTILINE,
        ):
            bindings.add((kind.title(), table, name.strip().strip("'")))
    return bindings


def bindings(
    expression: object, aliases: dict | None = None
) -> Iterator[tuple[str, str, str]]:
    if isinstance(expression, list):
        for item in expression:
            yield from bindings(item, aliases)
    if isinstance(expression, dict):
        if "From" in expression:
            aliases = {
                **(aliases or {}),
                **{
                    source["Name"]: source["Entity"]
                    for source in expression["From"]
                    if "Entity" in source
                },
            }
        for kind in ("Column", "Measure"):
            if kind in expression:
                member = expression[kind]
                source = member.get("Expression", {}).get("SourceRef", {})
                table = source.get("Entity") or (aliases or {}).get(
                    source.get("Source")
                )
                if table:
                    yield kind, table, member["Property"]
        for value in expression.values():
            yield from bindings(value, aliases)


def literal(properties: dict, key: str) -> str:
    return (
        properties.get(key, {})
        .get("expr", {})
        .get("Literal", {})
        .get("Value", "")
        .strip("'")
    )


@cache
def schema(url: str) -> dict:
    address = urlparse(url)
    assert (
        address.scheme == "https" and address.hostname == "developer.microsoft.com"
    ), url
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def load_schema(url: str) -> Resource:
    return Resource.from_contents(schema(url))


def validate_schema(path: Path, document: dict, registry: Registry) -> None:
    if "$schema" in document:
        definition = schema(document["$schema"])
        for error in validator_for(definition)(
            definition, registry=registry
        ).iter_errors(document):
            raise ValueError(f"{path} at {error.json_path}: {error.message}")


def check_layout(page: dict, visuals: list[dict]) -> None:
    bounds = {}
    for visual in visuals:
        if visual.get("isHidden"):
            continue
        position = visual["position"]
        left, top = position["x"], position["y"]
        right, bottom = left + position["width"], top + position["height"]
        assert 0 <= left < right <= page["width"], (page["displayName"], visual["name"])
        assert 0 <= top < bottom <= page["height"], (
            page["displayName"],
            visual["name"],
        )
        bounds[visual["name"]] = (left, top, right, bottom)
    for first, second in combinations(bounds, 2):
        x1, y1, right1, bottom1 = bounds[first]
        x2, y2, right2, bottom2 = bounds[second]
        assert right1 <= x2 or right2 <= x1 or bottom1 <= y2 or bottom2 <= y1, (
            page["displayName"],
            first,
            second,
        )


def check_status_interactions(queries: dict, interactions: dict) -> None:
    (source,) = (name for name, fields in queries.items() if ORDER_STATUS in fields)
    (target,) = (name for name, fields in queries.items() if fields == {ALL_ORDERS})
    for name in queries.keys() - {source}:
        expected = "DataFilter" if name == target else "NoFilter"
        assert interactions.get((source, name)) == expected, (source, name, expected)


def check_date_window(visuals: list[dict], measures: set, start: str, end: str) -> None:
    (visual,) = (
        visual
        for visual in visuals
        if measures <= set(bindings(visual.get("visual", {}).get("query", {})))
    )
    (date_filter,) = (
        entry["filter"]
        for entry in visual["filterConfig"]["filters"]
        if DATE in bindings(entry["field"])
    )
    between = date_filter["Where"][0]["Condition"]["Between"]
    assert between["LowerBound"]["Literal"]["Value"] == f"datetime'{start}T00:00:00'"
    assert between["UpperBound"]["Literal"]["Value"] == f"datetime'{end}T00:00:00'"


def check(project: Path, *, schemas: bool) -> int:
    pbip = read(project)
    report = project.parent / next(
        artifact["report"]["path"]
        for artifact in pbip["artifacts"]
        if "report" in artifact
    )
    pbir = read(report / "definition.pbir")
    fields = model_fields(report / pbir["datasetReference"]["byPath"]["path"])
    definitions = report / "definition" / "pages"
    order = read(definitions / "pages.json")
    assert order["activePageName"] in order["pageOrder"]
    assert fields, "The TMDL model contains no fields"
    registry = Registry(retrieve=load_schema)
    if schemas:
        for path in [
            project,
            report / "definition.pbir",
            *sorted((report / "definition").rglob("*.json")),
        ]:
            validate_schema(path, read(path), registry)

    seen_pages = set()
    sync_groups: dict[tuple[str, str, str], set[str]] = {
        field: set() for field in SLICERS
    }
    count = 0
    for page_id in order["pageOrder"]:
        folder = definitions / page_id
        page = read(folder / "page.json")
        name = page["displayName"]
        assert page["name"] == page_id and name not in seen_pages, name
        seen_pages.add(name)
        assert page["width"] * 9 == page["height"] * 16, name
        visuals = [read(path) for path in sorted(folder.glob("visuals/*/visual.json"))]
        count += len(visuals)
        visual_ids = {visual["name"] for visual in visuals}
        assert len(visual_ids) == len(visuals), name
        check_layout(page, visuals)
        queries = {
            visual["name"]: set(bindings(visual["visual"]["query"]))
            for visual in visuals
            if "query" in visual.get("visual", {}) and not visual.get("isHidden")
        }
        interactions = {}
        for interaction in page.get("visualInteractions", []):
            assert {interaction["source"], interaction["target"]} <= visual_ids, name
            key = (interaction["source"], interaction["target"])
            assert key not in interactions, (name, key)
            interactions[key] = interaction["type"]
        for binding in bindings([page, *visuals]):
            assert binding in fields, (name, binding)

        if name in MAIN_PAGES:
            for field, mode in SLICERS.items():
                matches = [
                    visual
                    for visual in visuals
                    if not visual.get("isHidden")
                    and visual.get("visual", {}).get("visualType") == "slicer"
                    and field in bindings(visual["visual"].get("query", {}))
                ]
                assert len(matches) == 1, (name, field)
                visual = matches[0]
                slicer = visual["visual"]
                assert (
                    literal(slicer["objects"]["data"][0]["properties"], "mode") == mode
                ), name
                assert slicer["syncGroup"]["filterChanges"], name
                sync_groups[field].add(slicer["syncGroup"]["groupName"])
                for target, target_fields in queries.items():
                    if not target_fields & SLICERS.keys():
                        assert (
                            interactions.get((visual["name"], target)) == "DataFilter"
                        ), (
                            name,
                            field,
                            target,
                        )

        if name == "Executive Overview":
            check_status_interactions(queries, interactions)
            check_date_window(
                visuals,
                {
                    ("Measure", "Metrics", "Revenue YoY"),
                    ("Measure", "Metrics", "Revenue MoM"),
                },
                "2018-01-01",
                "2018-07-31",
            )
        if name == "Customer Analytics":
            check_date_window(
                visuals,
                {("Measure", "Metrics", "Projected 12 Month Revenue per Customer")},
                "2017-08-01",
                "2018-07-31",
            )

        if name in DRILL_FIELDS:
            assert page["visibility"] == "HiddenInViewMode"
            binding = page["pageBinding"]
            assert (
                binding["type"] == "Drillthrough"
                and binding.get("acceptsFilterContext", "Default") == "Default"
            )
            parameter = binding["parameters"][0]
            assert DRILL_FIELDS[name] in bindings(parameter["fieldExpr"])
            (bound,) = (
                entry
                for entry in page["filterConfig"]["filters"]
                if entry["name"] == parameter["boundFilter"]
            )
            assert DRILL_FIELDS[name] in bindings(bound["field"]), name
            assert any(COHORT_REVIEW in fields for fields in queries.values()), name
            actions = [
                action["properties"]
                for visual in visuals
                for action in visual.get("visual", {})
                .get("visualContainerObjects", {})
                .get("visualLink", [])
            ]
            assert any(
                literal(action, "type") == "Back" and literal(action, "show") == "true"
                for action in actions
            ), name

        if name == "Product and Seller Performance":
            rankings = {}
            targets = {}
            for visual in visuals:
                for top in visual.get("filterConfig", {}).get("filters", []):
                    if top["type"] != "TopN":
                        continue
                    top_query = top["filter"]["From"][0]["Expression"]["Subquery"][
                        "Query"
                    ]
                    key = next(bindings(top["field"]))
                    rankings[key] = top_query["Top"]
                    targets[key] = visual["name"]
                    assert REVENUE in bindings(top_query)
                    sort = visual["visual"]["query"]["sortDefinition"]["sort"][0]
                    assert sort["direction"] == "Descending" and REVENUE in bindings(
                        sort
                    )
                    if key != ("Column", "dim_products", "product_category"):
                        projected = set(
                            bindings(visual["visual"]["query"]["queryState"])
                        )
                        assert {
                            ("Measure", "Metrics", "Item Cohort Review Score"),
                            ("Measure", "Metrics", "Item Cohort Low Scoring Orders"),
                        } <= projected
            assert rankings == RANKINGS, rankings
            chart = targets[("Column", "dim_products", "product_category")]
            assert all(
                interactions.get((chart, target)) == "DataFilter"
                for target in targets.values()
                if target != chart
            ), name

    assert MAIN_PAGES | DRILL_FIELDS.keys() <= seen_pages, seen_pages
    assert all(len(groups) == 1 for groups in sync_groups.values()), sync_groups
    assert len({next(iter(groups)) for groups in sync_groups.values()}) == len(
        sync_groups
    )
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Olist.pbip project file")
    parser.add_argument(
        "--schemas",
        action="store_true",
        help="also validate against Microsoft JSON schemas",
    )
    args = parser.parse_args()
    count = check(args.project, schemas=args.schemas)
    print(
        f"Validated {count} visual definitions, canvas bounds, fields, sync groups, "
        "interactions, date windows, Top N, and drill-through bindings."
    )


if __name__ == "__main__":
    main()
