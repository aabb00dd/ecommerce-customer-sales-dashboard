"""Check Markdown file, image and heading links in selected project docs."""

import argparse
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

LINK = re.compile(r"\[[^\]\n]+\]\(([^ )\n]+)\)")
HEADING = re.compile(r"^\s*#{1,6}\s+(.+)$", re.M)


def check(paths: list[Path]) -> int:
    missing = []
    count = 0
    for document in paths:
        for target in LINK.findall(document.read_text()):
            url = urlsplit(target)
            if url.scheme or url.netloc:
                continue
            count += 1
            path = document.parent / unquote(url.path) if url.path else document
            if not path.exists():
                missing.append(f"{document}: {target}")
            elif url.fragment and path.suffix == ".md":
                slugs = {
                    re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
                    for heading in HEADING.findall(path.read_text())
                }
                if unquote(url.fragment) not in slugs:
                    missing.append(f"{document}: {target}")
    if missing:
        raise SystemExit("Unresolved local links:\n" + "\n".join(missing))
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("documents", type=Path, nargs="+")
    args = parser.parse_args()
    print(f"Verified {check(args.documents)} local documentation links.")


if __name__ == "__main__":
    main()
