#!/usr/bin/env python3
"""Build the bilingual docs: sync shared assets, build each language, write root redirect.

Usage:
    python scripts/build.py [--strict]     build everything into site/
    python scripts/build.py --serve en     live preview of one language (en or es)
    python scripts/build.py --sync-only    only copy shared assets
"""
import shutil
import subprocess
import sys
from pathlib import Path

from strip_png_metadata import find_metadata_chunks

ROOT = Path(__file__).resolve().parent.parent
LANGS = ["en", "es"]
SITE = ROOT / "site"

REDIRECT = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>Homelab</title>
<link rel="canonical" href="en/">
<link rel="alternate" hreflang="en" href="en/">
<link rel="alternate" hreflang="es" href="es/">
<noscript><meta http-equiv="refresh" content="0; url=en/"></noscript>
<script>
  var langs = navigator.languages || [navigator.language || "en"];
  var target = "en";
  for (var i = 0; i < langs.length; i++) {
    var l = String(langs[i]).slice(0, 2).toLowerCase();
    if (l === "es" || l === "en") { target = l; break; }
  }
  location.replace(target + "/" + location.search + location.hash);
</script>
</head>
<body><p><a href="en/">English</a> &middot; <a href="es/">Espa&ntilde;ol</a></p></body>
</html>
"""

# GitHub Pages serves the root 404.html for any missing path under the project
# site, at any depth, so links must be absolute (BASE matches extra.alternate).
BASE = "/homelab/"

NOT_FOUND = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="strict-origin-when-cross-origin">
<meta name="robots" content="noindex">
<title>404 · Homelab</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 36rem; margin: 15vh auto; padding: 0 1.5rem; line-height: 1.5; color: #222; background: #fff; }}
  @media (prefers-color-scheme: dark) {{ body {{ color: #ddd; background: #1e2129; }} a {{ color: #8fa3ff; }} }}
  h1 {{ font-size: 3rem; margin: 0 0 1rem; }}
  section + section {{ margin-top: 2rem; }}
</style>
</head>
<body>
<h1>404</h1>
<section lang="en">
  <p>This page does not exist.</p>
  <p><a href="{BASE}en/">Go to the English home page</a></p>
</section>
<section lang="es">
  <p>Esta p&aacute;gina no existe.</p>
  <p><a href="{BASE}es/">Ir a la portada en espa&ntilde;ol</a></p>
</section>
</body>
</html>
"""


def sync_assets() -> None:
    """Copy shared/{css,js,img} into docs_<lang>/assets (gitignored)."""
    for lang in LANGS:
        dest = ROOT / f"docs_{lang}" / "assets"
        if dest.exists():
            shutil.rmtree(dest)
        for sub in ("css", "js", "img"):
            shutil.copytree(ROOT / "shared" / sub, dest / sub)


def check_png_metadata() -> bool:
    """Refuse PNGs in shared/img/ that carry text, EXIF or timestamp chunks (may leak GPS)."""
    ok = True
    for png in sorted((ROOT / "shared" / "img").rglob("*.png")):
        found = find_metadata_chunks(png)
        if found:
            ok = False
            rel = png.relative_to(ROOT).as_posix()
            print(f"ERROR: {rel} has metadata chunks: {', '.join(found)}", file=sys.stderr)
            print(f"       run: python scripts/strip_png_metadata.py {rel}", file=sys.stderr)
    return ok


def main() -> int:
    if not check_png_metadata():
        return 1
    sync_assets()
    if "--sync-only" in sys.argv:
        return 0
    if "--serve" in sys.argv:
        lang = sys.argv[sys.argv.index("--serve") + 1]
        return subprocess.call(
            [sys.executable, "-m", "zensical", "serve", "-f", f"zensical.{lang}.toml"], cwd=ROOT
        )
    if SITE.exists():
        shutil.rmtree(SITE)
    for lang in LANGS:
        cmd = [sys.executable, "-m", "zensical", "build", "-c", "-f", f"zensical.{lang}.toml"]
        if "--strict" in sys.argv:
            cmd.append("-s")
        print(f"==> Building {lang}", flush=True)
        if subprocess.call(cmd, cwd=ROOT) != 0:
            return 1
    (SITE / "index.html").write_text(REDIRECT, encoding="utf-8")
    (SITE / "404.html").write_text(NOT_FOUND, encoding="utf-8")
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    print("==> Done: site/ (en, es, index.html, 404.html)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
