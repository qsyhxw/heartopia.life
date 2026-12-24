#!/usr/bin/env python3
"""Site-wide NitroPay 2368 coverage & trust-page exclusion guard (stdlib only)."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", "node_modules", "_private", "tests", ".artifacts", "backups", "outputs"}
SKIP_PREFIXES = ("google", "yandex_", "baidu_verify", "bing")
TRUST_RE = re.compile(r'(?:^|/)(?:about|contact|privacy|privacy-policy|terms|disclaimer|404)(?:/|\.html|$)', re.I)
NOINDEX_RE = re.compile(r'<meta[^>]+name=["\x27]robots["\x27][^>]+noindex|<meta[^>]+http-equiv=["\x27]refresh["\x27]', re.I)
LOADER_RE = re.compile(r's\.nitropay\.com/ads-(\d+)\.js', re.I)
ADSENSE_RE = re.compile(r'pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js', re.I)


def main():
    errors = []
    content_count = 0
    trust_count = 0
    for path in sorted(ROOT.rglob("*.htm*")):
        if not path.is_file() or path.suffix.lower() not in (".html", ".htm"):
            continue
        rel = path.relative_to(ROOT).as_posix()
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts[:-1]):
            continue
        if path.name.lower().startswith(SKIP_PREFIXES):
            continue
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
        loaders = LOADER_RE.findall(text)
        has_adsense = bool(ADSENSE_RE.search(text))
        if has_adsense:
            errors.append(f"{rel}: unexpected AdSense script on NitroPay site")
        if TRUST_RE.search(rel):
            trust_count += 1
            if loaders or "window.nitroAds" in text:
                errors.append(f"{rel}: trust/404 page must not contain NitroPay ads")
            continue
        if NOINDEX_RE.search(text):
            continue
        content_count += 1
        if loaders != ["2368"]:
            errors.append(f"{rel}: expected 1 NitroPay loader 2368, got {loaders}")
        if "window.nitroAds" not in text:
            errors.append(f"{rel}: missing window.nitroAds stub")
    if errors:
        for e in errors:
            print("FAIL:", e)
        return 1
    print(f"ADS_PASS: {content_count} indexable content pages verified with NitroPay 2368; {trust_count} trust/404 pages clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
