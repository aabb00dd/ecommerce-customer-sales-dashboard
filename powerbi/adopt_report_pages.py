"""Add Olist's new pages to a separate copy of the user's enhanced PBIR project."""

import argparse
import json
import shutil
import uuid
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
ORIGINAL_PAGES = ("Executive Overview", "Customer Analytics", "Logistics and Delivery")
NEW_PAGES = ("Product and Seller Performance", "Seller Detail", "Product Detail")
SLICER_FIELDS = {("dim_date", "date_day"), ("dim_location", "state")}
LOCAL_FILES = shutil.ignore_patterns(".pbi", "*.pbix", "*.pbit", ".env", ".git")


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def pages(report: Path) -> tuple[Path, dict, dict[str, Path]]:
    parent = report / "definition" / "pages"
    order = read(parent / "pages.json")
    by_title = {}
    for page_id in order["pageOrder"]:
        path = parent / page_id / "page.json"
        title = read(path)["displayName"]
        if title in by_title:
            raise ValueError(f"Multiple pages named {title!r}")
        by_title[title] = path
    return parent, order, by_title


def slicer_field(data: dict) -> tuple[str, str] | None:
    visual = data.get("visual", {})
    if visual.get("visualType") != "slicer":
        return None
    projections = (
        visual.get("query", {})
        .get("queryState", {})
        .get("Values", {})
        .get("projections", [])
    )
    if len(projections) != 1:
        return None
    column = projections[0]["field"].get("Column", {})
    source = column.get("Expression", {}).get("SourceRef", {}).get("Entity")
    field = (source, column.get("Property"))
    return field if field in SLICER_FIELDS else None


def visual_files(page: Path) -> list[tuple[Path, dict]]:
    return [
        (path, read(path)) for path in sorted(page.parent.glob("visuals/*/visual.json"))
    ]


def sync_slicers(page: Path, template: Path) -> None:
    originals = visual_files(page)
    existing = {}
    for path, data in originals:
        key = slicer_field(data)
        if key in existing:
            raise ValueError(f"{page.parent.name}: several slicers are bound to {key}")
        if key:
            existing[key] = (path, data)

    for _, reference in visual_files(template):
        key = slicer_field(reference)
        if not key:
            continue
        if key in existing:
            path, data = existing[key]
            visual = data["visual"]
            visual["syncGroup"] = reference["visual"]["syncGroup"]
            objects = visual.setdefault("objects", {})
            data_properties = objects.setdefault("data", [{"properties": {}}])[0][
                "properties"
            ]
            data_properties["mode"] = reference["visual"]["objects"]["data"][0][
                "properties"
            ]["mode"]
            for row in objects.get("general", []):
                row.get("properties", {}).pop("filter", None)
            for value in ("startDate", "endDate"):
                data_properties.pop(value, None)
            data["isHidden"] = False
        else:
            data = reference
            data["name"] = uuid.uuid5(
                uuid.NAMESPACE_URL, f"olist/{page.parent.name}/{key}"
            ).hex[:20]
            path = page.parent / "visuals" / data["name"] / "visual.json"
        data["position"] = reference["position"]
        write(path, data)


def fit_existing_visuals(page_file: Path, template: Path) -> None:
    page = read(page_file)
    width, height = page["width"], page["height"]
    template_page = read(template)
    page["width"], page["height"] = template_page["width"], template_page["height"]
    page.setdefault("objects", {})["background"] = template_page["objects"][
        "background"
    ]
    write(page_file, page)

    template_header = next(
        data
        for _, data in visual_files(template)
        if data.get("visual", {}).get("visualType") == "textbox"
        and data["position"]["y"] < 100
    )
    has_header = False
    for path, data in visual_files(page_file):
        if slicer_field(data):
            continue
        visual = data.get("visual", {})
        if visual.get("visualType") == "textbox":
            for grouping in visual.get("objects", {}).get("general", []):
                paragraphs = grouping.get("properties", {}).get("paragraphs", [])
                text = "".join(
                    run.get("value", "")
                    for para in paragraphs
                    for run in para.get("textRuns", [])
                )
                if text.strip().casefold() == page["displayName"].casefold():
                    data["position"] = template_header["position"]
                    visual["objects"] = template_header["visual"]["objects"]
                    has_header = True
                    break
            if has_header and data["position"] == template_header["position"]:
                write(path, data)
                continue
        position = data["position"]
        grouped = bool(data.get("parentGroupName"))
        # Group children stay relative to their group's transformed top-left corner.
        position.update(
            x=round(position["x"] * 1552 / width, 2) + (0 if grouped else 24),
            y=round(position["y"] * 736 / height, 2) + (0 if grouped else 132),
            width=round(position["width"] * 1552 / width, 2),
            height=round(position["height"] * 736 / height, 2),
        )
        write(path, data)
    if not has_header:
        new_name = uuid.uuid5(
            uuid.NAMESPACE_URL, f"olist/{page_file.parent.name}/heading"
        ).hex[:20]
        template_header["name"] = new_name
        write(page_file.parent / "visuals" / new_name / "visual.json", template_header)


def projected_measures(visual: dict) -> set[str]:
    return {
        projection["field"]["Measure"]["Property"]
        for role in visual.get("visual", {})
        .get("query", {})
        .get("queryState", {})
        .values()
        for projection in role.get("projections", [])
        if "Measure" in projection["field"]
    }


def apply_period_defaults(page: Path, template: Path) -> None:
    for _, reference in visual_files(template):
        filters = reference.get("filterConfig", {}).get("filters", [])
        dates = [
            entry
            for entry in filters
            if entry.get("type") == "Advanced"
            and entry.get("field", {}).get("Column", {}).get("Property") == "date_day"
        ]
        if not dates:
            continue
        reference_measures = projected_measures(reference)
        for path, data in visual_files(page):
            measures = projected_measures(data)
            if not measures & reference_measures:
                continue
            if measures - reference_measures:
                print(
                    f"Review the default period for mixed-measure visual {data['name']}."
                )
                continue
            existing = data.setdefault("filterConfig", {}).setdefault("filters", [])
            existing_fields = {
                json.dumps(item.get("field", {}), sort_keys=True) for item in existing
            }
            existing.extend(
                entry
                for entry in dates
                if json.dumps(entry["field"], sort_keys=True) not in existing_fields
            )
            write(path, data)


def integrate(project: Path, destination: Path) -> None:
    source = project.parent.resolve()
    target = destination.resolve()
    if target.exists() or target.is_relative_to(source):
        raise ValueError(
            "Choose a new output directory outside the Desktop project folder"
        )
    report = source / "Olist.Report"
    model = source / "Olist.SemanticModel"
    if (
        not project.is_file()
        or not (report / "definition.pbir").is_file()
        or not model.is_dir()
    ):
        raise ValueError(
            "The source must contain Olist.pbip, Olist.Report, and Olist.SemanticModel"
        )
    _, _, originals = pages(report)
    missing = set(ORIGINAL_PAGES) - originals.keys()
    collisions = set(NEW_PAGES) & originals.keys()
    if missing or collisions:
        raise ValueError(
            f"Report pages do not match the starting state. Missing={missing}; already present={collisions}"
        )

    _, _, templates = pages(PACKAGE / "Olist.Report")
    target.mkdir(parents=True)
    shutil.copy2(project, target / "Olist.pbip")
    shutil.copytree(model, target / model.name, ignore=LOCAL_FILES)
    shutil.copytree(report, target / report.name, ignore=LOCAL_FILES)
    parent, order, originals = pages(target / report.name)

    for title in ORIGINAL_PAGES:
        fit_existing_visuals(originals[title], templates[title])
        sync_slicers(originals[title], templates[title])
        apply_period_defaults(originals[title], templates[title])

    for title in NEW_PAGES:
        template = templates[title].parent
        shutil.copytree(template, parent / template.name)
        order["pageOrder"].append(template.name)
    write(parent / "pages.json", order)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="existing Olist.pbip to copy")
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="new directory for the combined report",
    )
    args = parser.parse_args()
    integrate(args.project, args.output)
    print(args.output / "Olist.pbip")


if __name__ == "__main__":
    main()
