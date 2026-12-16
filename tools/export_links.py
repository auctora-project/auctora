#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Open the download links of a Claude organization export in your browser.

Organization exports arrive as a manifest JSON listing several files, each with
its own short-lived download link. The links need your signed-in browser, so
this script writes a small local page with one link per file (conversations
first) and opens it. Click each link once and let the download finish.

  python tools/export_links.py PATH/TO/manifest-....json

The page is written outside this repository (default ~/auctora-export/) and
contains live download links: delete it when you are done.
"""
import argparse
import html
import json
import sys
import webbrowser
from pathlib import Path

ORDER = ["conversations", "projects"]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("manifest")
    p.add_argument("--out", default=str(Path.home() / "auctora-export" / "links.html"))
    p.add_argument("--no-open", action="store_true")
    a = p.parse_args()

    data = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    files = data.get("data_files") if isinstance(data, dict) else None
    if not files:
        print("This file has no data_files list; is it an export manifest?")
        return 1
    files = sorted(files, key=lambda f: (ORDER.index(f.get("category")) if f.get("category") in ORDER
                                         else len(ORDER), f.get("batch_index", 0)))
    rows = "".join(
        f'<li><a href="{html.escape(f["export_url"], quote=True)}" download="{html.escape(f["filename"])}">'
        f'{html.escape(f["filename"])}</a> <small>({html.escape(f.get("category", ""))})</small></li>'
        for f in files)
    page = ("<!doctype html><meta charset=utf-8><title>Claude export files</title>"
            "<h1>Claude export files</h1>"
            "<p>Click each link once and let it finish. Links expire 24 hours after they were "
            "created and may stop working once used. <b>Delete this page afterwards.</b></p>"
            f"<ol>{rows}</ol>")
    out = Path(a.out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"Wrote {out} ({len(files)} links). Delete it when the downloads are done.")
    if not a.no_open:
        webbrowser.open(out.resolve().as_uri())
    return 0


if __name__ == "__main__":
    # Consoles with a legacy code page (e.g. cp949 on Korean Windows) cannot
    # print every character (such as an em dash in a conversation title).
    # Replace what cannot be shown instead of crashing.
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
