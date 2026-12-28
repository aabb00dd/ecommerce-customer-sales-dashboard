"""Pack the checked-in Fabric notebook source into an importable .ipynb."""

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source = (
        Path(__file__).with_name("publish_lakehouse.py").read_text(encoding="utf-8")
    )
    parameters, notebook = source.split("# Separate notebook cell.", 1)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Synapse PySpark",
                "language": "Python",
                "name": "synapse_pyspark",
            },
            "language_info": {"name": "python"},
        },
        "cells": [
            {
                "cell_type": "code",
                "id": "olist-parameters",
                "metadata": {"tags": ["parameters"]},
                "execution_count": None,
                "outputs": [],
                "source": parameters.splitlines(keepends=True),
            },
            {
                "cell_type": "code",
                "id": "olist-gold-publish",
                "metadata": {},
                "execution_count": None,
                "outputs": [],
                "source": ("# " + notebook.lstrip()).splitlines(keepends=True),
            },
        ],
    }
    args.output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
