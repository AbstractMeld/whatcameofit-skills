#!/usr/bin/env bash
set -euo pipefail

# Build self-contained .skill and .zip bundles under dist/ for Claude.ai / Claude Desktop
# drag-and-drop installation. Deterministic file ordering and timestamps.

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
SKILLS_DIR="$ROOT_DIR/skills"

rm -rf "$DIST_DIR"
mkdir -p "$DIST_DIR"

python3 - "$SKILLS_DIR" "$DIST_DIR" <<'PY'
import pathlib
import sys
import zipfile

skills_dir = pathlib.Path(sys.argv[1])
dist_dir = pathlib.Path(sys.argv[2])

skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())
if not skill_dirs:
    raise SystemExit("No skills found under skills/")

FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)

for skill_dir in skill_dirs:
    name = skill_dir.name
    files = sorted(
        p for p in skill_dir.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc")
    )
    for ext in (".skill", ".zip"):
        out_path = dist_dir / f"{name}{ext}"
        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for file_path in files:
                arcname = str(pathlib.Path(name) / file_path.relative_to(skill_dir))
                info = zipfile.ZipInfo(arcname, date_time=FIXED_ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = (file_path.stat().st_mode & 0xFFFF) << 16
                zf.writestr(info, file_path.read_bytes())
    print(f"Built dist/{name}.skill and dist/{name}.zip ({len(files)} file(s))")
PY
