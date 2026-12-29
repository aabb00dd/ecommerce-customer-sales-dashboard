"""Render readable Markdown and a Mermaid dependency graph from a dbt manifest."""

import argparse
import json
from pathlib import Path


def generate(manifest, output):
    entities = {
        key: node
        for key, node in (manifest["sources"] | manifest["nodes"]).items()
        if node["resource_type"] in {"source", "model", "snapshot"}
    }
    identifiers = {key: f"n{i}" for i, key in enumerate(sorted(entities))}
    lineage = [
        "# dbt lineage",
        "",
        "Generated from the dbt manifest with product history enabled. Solid edges are dbt dependencies. Dotted edges show the Gold publication boundary.",
        "",
        "```mermaid",
        "flowchart LR",
    ]
    for key in sorted(entities):
        node = entities[key]
        prefix = f"{node['source_name']}." if node["resource_type"] == "source" else ""
        lineage.append(f'    {identifiers[key]}["{prefix}{node["name"]}"]')
    for key in sorted(entities):
        node = entities[key]
        for upstream in sorted(node.get("depends_on", {}).get("nodes", [])):
            if upstream in identifiers:
                lineage.append(f"    {identifiers[upstream]} --> {identifiers[key]}")
        if node.get("source_name") == "published_gold":
            upstream = f"model.olist_analytics.{node['name']}"
            lineage.append(
                f"    {identifiers[upstream]} -. atomic publication .-> {identifiers[key]}"
            )
    lineage.extend(
        [
            "```",
            "",
            "[Data dictionary](data-dictionary.md) · [Data governance](governance.md)",
            "",
        ]
    )
    (output / "lineage.md").write_text("\n".join(lineage))

    dictionary = [
        "# Data dictionary",
        "",
        "Generated from version-controlled dbt descriptions and classifications. The data types describe the database columns. Published Gold source aliases point to the documented Gold models.",
        "",
        "[Lineage](lineage.md) · [Access and retention](governance.md)",
        "",
    ]
    for node in sorted(
        entities.values(),
        key=lambda n: (n.get("source_name", n["resource_type"]), n["name"]),
    ):
        if node.get("source_name") == "published_gold":
            continue
        name = (
            f"{node['source_name']}.{node['name']}"
            if "source_name" in node
            else node["name"]
        )
        dictionary.extend(
            [
                f"## {name}",
                "",
                node.get("description", "").rstrip()
                or ("Ephemeral typed input used by downstream Gold models."),
                "",
            ]
        )
        source_file = node.get("meta", {}).get("source_file")
        if source_file:
            dictionary.extend([f"Input file: `{source_file}`.", ""])
        if node["columns"]:
            dictionary.extend(
                ["| Column | Type | Classification | Meaning |", "|---|---|---|---|"]
            )
        for field in node["columns"].values():
            meta = field.get("config", {}).get("meta") or field.get("meta", {})
            desc = (
                field.get("description", "")
                .strip()
                .replace("|", "\\|")
                .replace("\n", " ")
            )
            dictionary.append(
                f"| `{field['name']}` | {field.get('data_type') or 'Derived'} | "
                f"{meta.get('classification', 'analytical')} | {desc} |"
            )
        dictionary.append("")
    (output / "data-dictionary.md").write_text("\n".join(dictionary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, default=Path("docs"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    generate(json.loads(args.manifest.read_text()), args.out)


if __name__ == "__main__":
    main()
