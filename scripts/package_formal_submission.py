"""Package a fixed Git commit and reviewed media; never publish or include local envs."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import package_pre_submission as policy

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-13"
PDF = f"PaperPilot-formal-introduction-technical-{DATE}.pdf"
VIDEO = ROOT / "tmp/release-1213/PaperPilot-demo.mp4"


def minimal_source(files, snapshot):
    """Ship runtime and self-contained tests without historical acceptance tools."""
    standalone = {
        "README.md", ".gitattributes", ".gitignore", "LICENSE", *policy.TEMPLATES,
        "docker-compose.yml", "docker-compose.dev.yml", "docker-compose.lite.yml",
        "docker-compose.prod.yml", "docker-compose.bge-gpu.yml", "deploy/Caddyfile",
        "docs/public-deployment.md", "backend/evals/real_pdf_comparison_grounded.json",
        "backend/scripts/evaluate_real_pdf_comparison.py", "docs/pdf-regression-corpus.json",
        "frontend/e2e/realPdfComparison.mjs", "frontend/e2e/pdfRenderReady.mjs",
        "backend/scripts/__init__.py", "backend/scripts/check_bge_services.py",
        "backend/scripts/reindex_vectors.py", "backend/scripts/evaluate_metric_review.py",
        "backend/requirements.txt", "backend/requirements-dev.txt", "backend/pyproject.toml",
        "backend/requirements-plotting.txt", "backend/Dockerfile", "backend/.dockerignore",
        "frontend/Dockerfile", "frontend/.dockerignore", "frontend/next-env.d.ts",
        "frontend/next.config.mjs", "frontend/package.json", "frontend/package-lock.json",
        "frontend/tsconfig.json", "scripts/start.ps1", "scripts/stop.ps1", "scripts/status.ps1",
        "scripts/dev.ps1", "scripts/check_runtime.ps1", "scripts/deploy.sh",
        "scripts/verify_public_demo.sh",
    }
    selected = set()
    for path in files:
        name = path.as_posix()
        if name in standalone or name.startswith(("backend/app/", "frontend/app/",
                                                  "frontend/components/", "frontend/lib/")):
            selected.add(path)
        elif name.startswith("backend/tests/") and path.suffix == ".py":
            text = snapshot.read(name).decode("utf-8-sig")
            if not re.search(r"""(?:from|import) scripts\b|scripts/|/ ["'](?:scripts|evals|docs)["']|/evals/""", text):
                selected.add(path)
    missing = standalone - {"LICENSE", "backend/scripts/__init__.py"} - {p.as_posix() for p in selected}
    if missing:
        raise ValueError(f"Missing required files: {sorted(missing)}")
    return selected


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(
        ["git", "-c", f"safe.directory={ROOT.as_posix()}", *args], cwd=ROOT
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--source-only", action="store_true", help="Stage a source archive for isolated tests")
    args = parser.parse_args()
    commit = git("rev-parse", "--verify", args.ref + "^{commit}").decode().strip()
    dest = ROOT / f"output/final-submission/{DATE}-clean"
    if not args.source_only and dest.exists():
        raise ValueError("Destination already exists; preserve it or move it before rebuilding")

    known_secrets = []
    for name in (".env", ".env.bge", ".env.production"):
        path = ROOT / name
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if "=" not in line or line.lstrip().startswith("#"):
                continue
            key, value = line.split("=", 1)
            value = value.strip().strip("\"'")
            if key.strip() == "MINIO_SECRET_KEY":
                template = (ROOT / ".env.example").read_text(encoding="utf-8")
                if line in template.splitlines():
                    continue
            if re.search(r"KEY|TOKEN|SECRET|PASSWORD", key, re.I) and len(value) >= 16:
                known_secrets.append(value.encode())
    pattern = re.compile(rb"sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{25,}|-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----")

    def scan(data, label):
        if pattern.search(data) or any(value in data for value in known_secrets):
            raise ValueError(f"Credential-like content; packaging stopped: {label}")

    audit = ROOT / f"tmp/formal-package-{DATE}"
    audit.mkdir(parents=True, exist_ok=True)
    source = audit / "PaperPilot-source.zip"
    with ZipFile(BytesIO(git("archive", "--format=zip", commit))) as snapshot:
        files = [Path(i.filename) for i in snapshot.infolist()
                 if not i.is_dir() and policy.allowed(Path(i.filename))]
        selected = minimal_source(files, snapshot)
        entries = []
        with ZipFile(source, "w", ZIP_DEFLATED) as archive:
            for path in sorted(selected):
                name = path.as_posix()
                if path.is_absolute() or ".." in path.parts:
                    raise ValueError(f"Unsafe path: {path}")
                data = snapshot.read("docs/formal-source-readme.md" if name == "README.md" else name)
                if path.as_posix() == "README.md":
                    data += f"\n源码基准提交为 {commit}\n".encode()
                scan(data, path.as_posix())
                archive.writestr("PaperPilot-source/" + path.as_posix(), data)
                entries.append({"path": path.as_posix(), "bytes": len(data), "sha256": sha(data)})
        with ZipFile(source) as archive:
            if archive.testzip():
                raise ValueError("Corrupt source archive")
        version = {
            "date": DATE, "git_commit": commit,
            "repository": "https://github.com/Sana-114/PDF-AGENT",
            "kind": "allowlisted committed source snapshot",
            "package_only_override": "README.md from committed docs/formal-source-readme.md",
            "source_files": len(entries), "source_zip_sha256": sha(source.read_bytes()),
            "external_submission_complete": False,
        }
        manifest = {**version, "files": entries,
                    "omitted_paths": sorted(p.as_posix() for p in set(files) - selected)}
        # Audit details are local build records, not reviewer-facing deliverables.
        (audit / "source-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.source_only:
        print(source, len(entries))
        return
    media = {"PaperPilot-introduction.pdf": ROOT / "output/pdf" / PDF,
             "PaperPilot-demo.mp4": VIDEO}
    payload = {source.name: source, **media}
    bundle = audit / "PaperPilot-submission.zip"
    with ZipFile(bundle, "w", ZIP_DEFLATED) as archive:
        for name, path in payload.items():
            archive.write(path, name)
    with ZipFile(bundle) as archive:
        if archive.testzip() or archive.namelist() != list(payload):
            raise ValueError("Unexpected submission archive contents")
        for name, path in payload.items():
            if sha(archive.read(name)) != sha(path.read_bytes()):
                raise ValueError(f"Content mismatch: {name}")
    deliverables = {bundle.name: bundle, **media}
    checks = [sha(path.read_bytes()) + "  " + name for name, path in deliverables.items()]
    (audit / "SHA256SUMS.txt").write_text("\n".join(checks) + "\n", encoding="utf-8")
    dest.mkdir(parents=True)
    for name, path in deliverables.items():
        (dest / name).write_bytes(path.read_bytes())
    print(json.dumps({"bundle": str(dest / bundle.name), "bytes": bundle.stat().st_size,
                      "source_files": len(entries), "git_commit": commit}, ensure_ascii=False))


if __name__ == "__main__":
    main()
