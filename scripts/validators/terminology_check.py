"""Offline terminology-only entry point; never builds or accesses data/providers."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from scripts.validators.controlled_vocabulary import scan_controlled_vocabulary, load_yaml

ROOT_TEXT = ("README.md", "REPRODUCE.md", "DATA_DICTIONARY.md", "PIPELINE.md", "RESULTS.md", "THIRD_PARTY_NOTICES.md")
MAIN_SOURCES = ("manuscript/versions/medrxiv/main_manuscript.md", "manuscript/versions/jce/main_manuscript.md", "manuscript/main_manuscript.md", "manuscript/supplementary/supplementary_material.md", "manuscript/figure_captions.md", "manuscript/controlled_vocabulary.md")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wordprocessing_text(xml: bytes) -> str:
    """Formatting runs do not introduce spaces; paragraph/cell breaks do."""
    namespace = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    paragraphs = []
    for paragraph in ET.fromstring(xml).iter(namespace + "p"):
        parts = []
        for element in paragraph.iter():
            if element.tag == namespace + "t":
                parts.append(element.text or "")
            elif element.tag in {namespace + "tab", namespace + "br", namespace + "cr"}:
                parts.append(" ")
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs)


def source_revision(root: Path) -> str | None:
    """Read ref metadata only; no Git subprocess or object/history access."""
    git = root / ".git"
    if git.is_file():
        git = (root / git.read_text().strip().removeprefix("gitdir: ")).resolve()
    head = git / "HEAD"
    if not head.is_file():
        return None
    value = head.read_text().strip()
    if not value.startswith("ref: "):
        return value
    ref = git / value[5:]
    if ref.is_file():
        return ref.read_text().strip()
    packed = git / "packed-refs"
    for line in packed.read_text().splitlines() if packed.is_file() else []:
        if line.endswith(" " + value[5:]):
            return line.split()[0]
    return None


def inventory(root: Path) -> tuple[list[Path], list[Path], list[dict], list[dict]]:
    from scripts.release.export_public_repo import include_path
    paths = {root / p for p in ROOT_TEXT + MAIN_SOURCES}
    for directory in ("manuscript", "formal", "workflow", "workpacks"):
        paths.update(p for p in (root / directory).rglob("*.md") if include_path(p.relative_to(root).as_posix()))
    for prefix in ("manuscript/versions/medrxiv", "manuscript/versions/jce", "manuscript/sections"):
        paths.update((root / prefix).glob("*.md"))
    paths.update((root / "runs/stage9-manuscript-checks/tables").glob("*.md"))
    missing = [{"surface": str(p.relative_to(root)), "reason": "required source missing"} for p in paths if not p.is_file()]
    manifest_path = root / "manuscript/figures/figure_package_manifest.json"
    metadata, figures = [], []
    if not manifest_path.is_file():
        missing.append({"surface": "figure inventory", "reason": "figure package manifest missing"})
    else:
        manifest = json.loads(manifest_path.read_text())
        for item in manifest.get("figures", []):
            name = (item.get("output") or {}).get("path", "")
            if not name.startswith("manuscript/figures/") or ".." in name.split("/"):
                missing.append({"surface": str(item.get("manifest_id")), "reason": "unsafe figure path"})
                continue
            image = root / name
            candidates = []
            for source in item.get("sources", []):
                source_path = root / source["path"]
                candidates.extend([source_path.with_suffix(".render.json"), source_path.parent / "supplementary_exact_figures.render.json"])
                if source["path"].startswith("runs/contract-check/reporter/manifests/") and source_path.suffix == ".json":
                    candidates.append(source_path)
            render = next((p for p in candidates if p.is_file()), image.with_suffix(".render.json"))
            # Account for every publication-visible figure, including outlined
            # SVG glyphs, through its source render-text record and visual QA.
            if not image.is_file() or not render.is_file():
                missing.append({"surface": name, "reason": "figure asset/render-text record missing"})
                continue
            metadata.append(render)
            text_record = image.with_suffix(".text.json")
            if not text_record.is_file():
                missing.append({"surface": name, "reason": "complete visible figure-text record missing; metadata alone is partial coverage"})
            else:
                capture = json.loads(text_record.read_text())
                if capture.get("schema_id") != "ps4lr_figure_text_v1" or capture.get("image_sha256") != sha(image) or not capture.get("texts"):
                    missing.append({"surface": name, "reason": "visible text record is empty or not bound to image"})
                else:
                    metadata.append(text_record)
            figures.append({"path": name, "sha256": sha(image), "render_text_path": str(render.relative_to(root)), "render_text_sha256": sha(render), "visual_review": "PENDING"})
        if not figures:
            missing.append({"surface": "figure inventory", "reason": "no visible figures accounted for"})
        metadata.append(manifest_path)
    return sorted(p for p in paths if p.is_file()), sorted(set(metadata)), missing, figures


def check(root: Path, *, semantic_review: Path | None = None, rendered_inventory: Path | None = None) -> dict:
    root = root.resolve()
    policy = root / "manuscript/controlled_vocabulary_policy.yaml"
    glossary = root / "manuscript/controlled_vocabulary.md"
    text, metadata, missing, figures = inventory(root)
    rendered = []
    if rendered_inventory is not None:
        inv = json.loads(rendered_inventory.read_text())
        if inv.get("schema_id") != "ps4lr_rendered_text_inventory_v1":
            missing.append({"surface": "rendered text", "reason": "inventory schema mismatch"})
        else:
            for doc in inv.get("documents", []):
                path = root / doc["text_path"]
                document = root / doc["document_path"]
                if not path.is_file() or not document.is_file() or sha(path) != doc["text_sha256"] or sha(document) != doc["document_sha256"] or not path.read_text().strip():
                    missing.append({"surface": doc.get("document_path"), "reason": "missing/unbound extracted text"})
                else:
                    text.append(path); rendered.append(doc)
            expected_docs = {"main_manuscript.pdf", "supplementary_material.pdf", "main_manuscript.docx", "supplementary_material.docx"}
            if {Path(d["document_path"]).name for d in rendered} != expected_docs:
                missing.append({"surface": "rendered text", "reason": "paired PDF/DOCX surfaces incomplete"})
    report = scan_controlled_vocabulary(text, policy_path=policy, render_metadata_paths=metadata)
    report["policy"] = policy.relative_to(root).as_posix()
    # Bind inventory hashes to portable paths, not a worker's scratch location.
    for key in ("scanned_files", "exceptions", "hard_failures", "warnings"):
        for item in report[key]:
            path = Path(item["path"])
            if path.is_absolute() and path.is_relative_to(root.resolve()):
                item["path"] = path.relative_to(root.resolve()).as_posix()
    bindings = {"glossary_sha256": sha(glossary), "policy_sha256": sha(policy), "scan_inventory_sha256": hashlib.sha256(json.dumps(report["scanned_files"], sort_keys=True).encode()).hexdigest()}
    review_status = "PENDING"
    dispositions = []
    if semantic_review is not None:
        review = json.loads(semantic_review.read_text())
        if all(review.get(k) == v for k, v in bindings.items()) and review.get("status") == "COMPLETE" and review.get("unresolved_findings") == []:
            review_status = "COMPLETE"
            dispositions = review.get("warning_dispositions", [])
    unresolved = [w for w in report["warnings"] if not any(d.get("path") == w["path"] and d.get("line") == w.get("line") and d.get("rule") == w["rule"] and d.get("reason") for d in dispositions)]
    report.update({"schema_id": "ps4lr_terminology_check_v1", "revision": "2026-09-29", "source_revision": source_revision(root), **bindings, "missing_surfaces": missing, "figure_surfaces": figures, "rendered_documents": rendered, "semantic_review_status": review_status, "warning_dispositions": dispositions, "unresolved_warnings": unresolved, "execution_contract": "offline; selected source/render text only; no provider/data/build imports or subprocesses"})
    report["status"] = "PASS" if not (report["hard_failures"] or missing or unresolved or review_status != "COMPLETE") else "BLOCKED"
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--out", type=Path, default=Path("release/medrxiv/audit/terminology_check.json"))
    parser.add_argument("--semantic-review", type=Path)
    parser.add_argument("--rendered-inventory", type=Path)
    args = parser.parse_args()
    report = check(args.repo_root, semantic_review=args.semantic_review, rendered_inventory=args.rendered_inventory)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": report["status"], "hard_failures": report["hard_fail_count"], "missing_surfaces": len(report["missing_surfaces"]), "semantic_review_status": report["semantic_review_status"]}))
    raise SystemExit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
