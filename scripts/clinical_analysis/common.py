from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd
import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCE_ROOT = Path("artifacts/source/clinical_analysis_v1")
DEFAULT_SELECTION_CONFIG = DEFAULT_SOURCE_ROOT / "selection_config.yaml"
AZPHEWAS_BASE_URL = "https://azphewas.com"

AZPHEWAS_500K_DATASET_ID = "6319c068-fd59-46d8-85ee-82d82482eb14"
AZPHEWAS_DATASET_ID_BY_SNAPSHOT = {
    "clinical_analysis_v1_analysis_subset_probe": AZPHEWAS_500K_DATASET_ID,
    "ukb_500k": AZPHEWAS_500K_DATASET_ID,
    "500k": AZPHEWAS_500K_DATASET_ID,
    "azphewas_wgs_500k": AZPHEWAS_500K_DATASET_ID,
}
DEFAULT_AZPHEWAS_TRAITS = "binary"
DEFAULT_CLINICAL_ANALYSIS_SEED = DEFAULT_SOURCE_ROOT / "seeds" / "acmg_sf_v32_official_gene_list_seed.csv"

LOCKED_ANALYSIS_SUBSET = {
    "BRCA1",
    "BRCA2",
    "PALB2",
    "MLH1",
    "MSH2",
    "MSH6",
    "LDLR",
    "MYBPC3",
    "HNF1A",
    "MYH7",
}

REQUEST_STATUS_SUCCESS = "success"
REQUEST_STATUS_SOURCE_NO_DATA = "source-no-data"
REQUEST_STATUS_FAILURE = "failure"
REQUEST_STATUSES = (REQUEST_STATUS_SUCCESS, REQUEST_STATUS_SOURCE_NO_DATA, REQUEST_STATUS_FAILURE)


def _default_seed_candidates() -> list[Path]:
    return [
        REPO_ROOT / "workflow" / "clinical_analysis" / "seeds" / "acmg_sf_v32_official_gene_list_seed.csv",
    ]


def resolve_azphewas_snapshot(snapshot_id: str) -> str:
    if not snapshot_id:
        raise SystemExit("snapshot-id is required")
    snapshot = str(snapshot_id).strip()
    if snapshot in AZPHEWAS_DATASET_ID_BY_SNAPSHOT:
        return AZPHEWAS_DATASET_ID_BY_SNAPSHOT[snapshot]
    if len(snapshot) == 36 and snapshot.count("-") == 4:
        return snapshot
    raise SystemExit(f"unrecognized snapshot-id: {snapshot!r}; expected dataset UUID or known snapshot name")


def azphewas_endpoint(
    *,
    base_url: str,
    family: str,
    dataset_id: str,
    gene: str,
    traits_type: str,
) -> str:
    family_map = {
        "glr": "glr",
        "gene_level": "glr",
        "gene": "glr",
        "vlr": "vlr",
        "variant_level": "vlr",
        "variant": "vlr",
    }
    family_key = str(family).lower().strip()
    family_id = family_map.get(family_key)
    if family_id not in {"glr", "vlr"}:
        raise SystemExit(f"unsupported endpoint family: {family!r}")
    return f"{base_url.rstrip('/')}/api/{family_id}/v1/{dataset_id}/gene/{gene}/associations/{traits_type}"


def azphewas_geneview_url(
    *,
    base_url: str,
    family: str,
    dataset_id: str,
    gene: str,
    traits_type: str,
) -> str:
    family_id = normalize_azphewas_family(family)
    return f"{base_url.rstrip('/')}/geneView/{dataset_id}/{gene}/{family_id}/{traits_type}"


def normalize_azphewas_family(value: str) -> str:
    family = str(value).strip().lower()
    if family in {"glr", "gene_level", "gene"}:
        return "glr"
    if family in {"vlr", "variant_level", "variant"}:
        return "vlr"
    raise SystemExit(f"unsupported endpoint family: {value!r}")


def load_official_seed_genes(path: str | Path = DEFAULT_CLINICAL_ANALYSIS_SEED) -> list[str]:
    seed_path = repo_path(path)
    if not seed_path.exists():
        if seed_path != repo_path(DEFAULT_CLINICAL_ANALYSIS_SEED):
            raise SystemExit(f"official seed CSV missing: {path}")

        for candidate in _default_seed_candidates():
            if candidate.exists():
                seed_path = candidate
                break
        else:
            raise SystemExit(f"official seed CSV missing: {path}")

    df = pd.read_csv(seed_path, dtype=str).fillna("")
    for column in ("gene", "official_gene", "official_gene_symbol"):
        if column in df.columns:
            genes = sorted(
                {
                    str(value).strip().upper()
                    for value in df[column].tolist()
                    if str(value).strip().upper()
                }
            )
            if genes:
                return genes
            break
    raise SystemExit(f"official seed CSV missing usable gene column: {path}")


def azphewas_fetch_headers(base_url: str) -> dict[str, str]:
    return {
        "Accept": "application/json",
        "User-Agent": "ps4lr-refutation/azphewas-clinical-fetch",
        "Origin": base_url.rstrip("/"),
        "Referer": f"{base_url.rstrip('/')}/",
    }


def azphewas_models_endpoint(*, base_url: str, dataset_id: str) -> str:
    return f"{base_url.rstrip('/')}/api/datasets/v1/{dataset_id}/collapsing_models"


def fetch_collapsing_models(
    *,
    base_url: str,
    dataset_id: str,
    timeout_seconds: float = 90.0,
    kind: str | None = None,
) -> tuple[list[str], dict[str, str]]:
    request = Request(azphewas_models_endpoint(base_url=base_url, dataset_id=dataset_id), headers=azphewas_fetch_headers(base_url))
    with urlopen(request, timeout=timeout_seconds) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if isinstance(payload, list):
        models = payload
    elif isinstance(payload, dict):
        candidate: Any = payload.get("data", payload.get("models", payload.get("items", [])))
        if isinstance(candidate, dict):
            for key in ("models", "items", "results", "rows"):
                if isinstance(candidate.get(key), list):
                    candidate = candidate[key]
                    break
        models = candidate if isinstance(candidate, list) else []
    else:
        models = []

    ids: list[str] = []
    names: dict[str, str] = {}
    for record in models:
        if not isinstance(record, dict):
            continue
        record_kind = str(record.get("kind", "")).strip()
        if kind and record_kind and record_kind != kind:
            continue
        model_id = ""
        for key in ("id", "uuid", "model_id", "collapsing_model_id", "modelUuid"):
            model_id = str(record.get(key, "")).strip()
            if model_id:
                break
        name = ""
        for key in ("name", "label", "display_name", "description"):
            name = str(record.get(key, "")).strip()
            if name:
                break
        if model_id:
            ids.append(model_id)
            names[model_id] = name or model_id

    return ids, names


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def build_azphewas_url(
    *,
    base_url: str,
    family: str,
    dataset_id: str,
    gene: str,
    traits_type: str,
    model_ids: list[str] | None = None,
    extra_query: dict[str, str] | None = None,
) -> tuple[str, dict[str, list[str]]]:
    base = azphewas_endpoint(
        base_url=base_url,
        family=family,
        dataset_id=dataset_id,
        gene=gene,
        traits_type=traits_type,
    )
    query: dict[str, list[str]] = {}
    if model_ids:
        query["collapsing_model_ids"] = list(model_ids)
    if extra_query:
        for key, value in extra_query.items():
            if key and value is not None:
                query[str(key)] = [str(value)]
    if not query:
        return base, {}
    encoded = urlencode(query, doseq=True)
    return f"{base}?{encoded}", query


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    return REPO_ROOT / candidate


def repo_relative(path: str | Path) -> str:
    resolved = repo_path(path).resolve()
    try:
        return str(resolved.relative_to(REPO_ROOT))
    except ValueError:
        return str(resolved)


def load_yaml(path: str | Path) -> Any:
    return yaml.safe_load(repo_path(path).read_text(encoding="utf-8"))


def load_json(path: str | Path) -> Any:
    return json.loads(repo_path(path).read_text(encoding="utf-8"))


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with repo_path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_record_hash(parts: Iterable[Any]) -> str:
    payload = json.dumps([_json_safe(part) for part in parts], sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _json_safe(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if hasattr(value, "item"):
        try:
            return _json_safe(value.item())
        except Exception:
            return str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return str(value)


def write_json(path: str | Path, payload: Any) -> None:
    target = repo_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(_json_safe(payload), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_yaml(path: str | Path, payload: Any) -> None:
    target = repo_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(yaml.safe_dump(_json_safe(payload), sort_keys=True), encoding="utf-8")


def write_csv(path: str | Path, frame: pd.DataFrame, columns: list[str] | None = None) -> None:
    target = repo_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if columns is not None:
        extra = [column for column in frame.columns if column not in columns]
        frame = frame[columns + sorted(extra)]
    frame.to_csv(target, index=False, lineterminator="\n")


def selection_config(path: str | Path = DEFAULT_SELECTION_CONFIG) -> dict[str, Any]:
    payload = load_yaml(path)
    if payload.get("status") != "locked":
        raise SystemExit(f"selection_config is not locked: {path}")
    return payload


def required_columns(config: dict[str, Any], schema_id: str) -> list[str]:
    try:
        required = config["schemas"][schema_id]["required_columns"]
    except KeyError as exc:
        raise SystemExit(f"schema {schema_id!r} missing from selection_config") from exc
    if isinstance(required, dict):
        return list(required)
    return list(required)


def validate_required_columns(frame: pd.DataFrame, required: Iterable[str], *, label: str) -> None:
    missing = [column for column in required if column not in frame.columns]
    if missing:
        raise SystemExit(f"{label} missing required columns: {', '.join(missing)}")


def source_record(path: str | Path) -> dict[str, Any]:
    target = repo_path(path)
    return {
        "path": repo_relative(target),
        "sha256": sha256_file(target),
        "bytes": target.stat().st_size,
    }


def http_json(
    url: str,
    *,
    headers: dict[str, str],
    timeout_seconds: float,
) -> tuple[dict[str, Any], int]:
    request = Request(url, headers=headers)
    with urlopen(request, timeout=timeout_seconds) as response:
        body = response.read().decode("utf-8")
        payload = json.loads(body)
        return payload, len(body)


def write_table_manifest(
    *,
    table_path: str | Path,
    manifest_path: str | Path,
    schema_id: str,
    stage: str,
    frame: pd.DataFrame,
    sources: list[str | Path],
    parameters: dict[str, Any] | None = None,
    notes: list[str] | None = None,
) -> None:
    payload = {
        "stage": stage,
        "schema_id": schema_id,
        "table": source_record(table_path),
        "rows": int(len(frame)),
        "columns": [str(column) for column in frame.columns],
        "sources": [source_record(source) for source in sources],
        "parameters": parameters or {},
        "notes": notes or [],
    }
    write_json(manifest_path, payload)


def coerce_numeric(series: pd.Series, column: str) -> pd.Series:
    coerced = pd.to_numeric(series, errors="coerce")
    if coerced.isna().any():
        bad = int(coerced.isna().sum())
        raise SystemExit(f"column {column!r} has {bad} non-numeric values")
    return coerced


def optional_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def canonical_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    return text in {"1", "true", "yes", "y", "pass"}


def mechanism_from_mask(mask: str) -> str:
    text = str(mask).strip()
    low = text.lower()
    if low in {"ptv", "ptv5pcnt"}:
        return "LoF_haploinsufficiency"
    if low in {"raredmg", "raredmg_mtr", "raredmgmtr", "flexdmg", "flexnonsynmtr"}:
        return "DN_missense"
    if low == "syn":
        return "other"
    if low in {"ur", "urmtr", "ptvraredmg"}:
        return "mixed"
    return "other"


def normalize_mask(mask: Any) -> str:
    text = str(mask).strip()
    aliases = {
        "raredmgmtr": "raredmg_mtr",
        "URMTR": "URmtr",
        "urmtr": "URmtr",
        "ur": "UR",
    }
    return aliases.get(text, aliases.get(text.lower(), text))


def mechanism_from_consequence(consequence: Any) -> str:
    text = str(consequence)
    lof_terms = (
        "frameshift_variant",
        "stop_gained",
        "splice_acceptor_variant",
        "splice_donor_variant",
        "start_lost",
    )
    if any(term in text for term in lof_terms):
        return "LoF_haploinsufficiency"
    if "missense_variant" in text:
        return "DN_missense"
    if "synonymous_variant" in text:
        return "other"
    return "other"


def mask_from_consequence(consequence: Any) -> str:
    mechanism = mechanism_from_consequence(consequence)
    if mechanism == "LoF_haploinsufficiency":
        return "ptv"
    if mechanism == "DN_missense":
        return "raredmg"
    if "synonymous_variant" in str(consequence):
        return "syn"
    return "UR"


def tier_label(rank: int) -> str:
    return {
        -4: "very_strong_benign",
        -3: "strong_benign",
        -2: "moderate_benign",
        -1: "supporting_benign",
        0: "vus",
        1: "supporting_path",
        2: "moderate_path",
        3: "strong_path",
        4: "very_strong_path",
    }[int(rank)]


def parse_model_association_payload(payload: Any) -> list[tuple[str | None, dict[str, Any]]]:
    """Extract a stable list of (model_id, payload_record) pairs from AZ payloads.

    The function supports both historical and current payload shapes used by AZPheWAS:
    - {'data': {'associations': {'uuid-a': [...]}}}
    - {'data': {'associations': [...]}}
    - {'associations': [...]}
    - [{'...': '...'}]
    """

    if payload is None:
        return []

    if isinstance(payload, list):
        return [(None, row) for row in payload if isinstance(row, dict)]

    if not isinstance(payload, dict):
        return []

    associations = payload
    if "data" in payload and isinstance(payload["data"], dict):
        associations = payload["data"]

    associations = associations.get("associations", associations)
    if isinstance(associations, dict):
        records: list[tuple[str | None, dict[str, Any]]] = []
        for model_id, rows in associations.items():
            if not isinstance(rows, list):
                continue
            for row in rows:
                if isinstance(row, dict):
                    records.append((str(model_id), row))
        return records

    if isinstance(associations, list):
        return [(None, row) for row in associations if isinstance(row, dict)]

    return []


def flatten_azphewas_payload(
    payload: Any,
    *,
    fallback_gene: str | None = None,
    include_model_id: bool = True,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for model_id, row in parse_model_association_payload(payload):
        cleaned: dict[str, Any] = {}
        for key, value in row.items():
            if key == "stats" and isinstance(value, dict):
                for stat_key, stat_value in value.items():
                    cleaned[stat_key] = stat_value
            else:
                cleaned[key] = value
        if include_model_id and model_id:
            cleaned.setdefault("associations_model_id", model_id)
        if fallback_gene and "gene" not in cleaned:
            cleaned["gene"] = fallback_gene
        rows.append(cleaned)
    return pd.DataFrame(rows)
