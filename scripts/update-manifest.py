#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Furkan Köykıran
"""Update bucket/fcode.json from the latest ftooling/fcode GitHub release."""

from __future__ import annotations

import json
import os
import pathlib
import re
import sys
import urllib.request

REPO = os.environ.get("FCODE_REPO", "ftooling/fcode")
MANIFEST = pathlib.Path("bucket/fcode.json")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+([-.][0-9A-Za-z.-]+)?$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def fetch(url: str) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "fcode-scoop-updater",
        },
    )
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def main() -> int:
    release = json.loads(fetch(f"https://api.github.com/repos/{REPO}/releases/latest"))
    tag = release["tag_name"]
    version = tag[1:] if tag.startswith("v") else tag
    if not VERSION_RE.fullmatch(version):
        raise SystemExit(f"invalid release tag: {tag}")

    sums = fetch(
        f"https://github.com/{REPO}/releases/download/{tag}/SHA256SUMS"
    ).decode("utf-8")
    asset = f"fcode-v{version}-x86_64-pc-windows-msvc.zip"
    digests: dict[str, str] = {}
    for line in sums.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        digest = parts[0].lower()
        name = parts[1].lstrip("*")
        if name.startswith("./"):
            name = name[2:]
        if not SHA256_RE.fullmatch(digest):
            raise SystemExit(f"malformed checksum for {name}")
        if name in digests and digests[name] != digest:
            raise SystemExit(f"conflicting checksums for {name}")
        digests[name] = digest
    if asset not in digests:
        raise SystemExit(f"missing checksum for {asset}")

    manifest = json.loads(MANIFEST.read_text())
    arch = manifest["architecture"]["64bit"]
    url = (
        f"https://github.com/{REPO}/releases/download/{tag}/{asset}"
    )
    arch["url"] = url
    arch["hash"] = digests[asset]
    arch["extract_dir"] = f"fcode-v{version}-x86_64-pc-windows-msvc"
    manifest["version"] = version

    autoupdate = manifest.get("autoupdate", {}).get("architecture", {}).get("64bit", {})
    if not autoupdate.get("hash", {}).get("url", "").endswith("/SHA256SUMS"):
        raise SystemExit("autoupdate must read SHA256SUMS")

    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"updated {MANIFEST} to {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
