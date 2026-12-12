"""
push_universal_to_kaggle.py - Builds the private 3-crew codebase dataset and pushes
ThousandSunny_Universal_Kaggle.ipynb to every configured Kaggle account.

Usage:
  python kaggle_workers/push_universal_to_kaggle.py           # Quick-save (no_run=True)
  python kaggle_workers/push_universal_to_kaggle.py --run     # Push & start GPU execution
"""

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).absolute().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env", override=False)

from clipper.core.kaggle_fleet import _KAGGLE_AUTH_LOCK, kaggle_fleet
from kaggle_workers.package_kaggle_bundle import build_bundle


DEFAULT_BUNDLE_ZIP = PROJECT_ROOT / "temp" / "thousand_sunny_kaggle_bundle.zip"
NOTEBOOK_PATH = PROJECT_ROOT / "ThousandSunny_Universal_Kaggle.ipynb"


def _patch_notebook_node_id(nb_text: str, node_id: str) -> str:
    nb = json.loads(nb_text)
    for cell in nb.get("cells", []):
        if cell.get("cell_type") == "code":
            joined = "".join(cell.get("source", []))
            if '"NODE_ID":' in joined:
                updated = joined.replace('"NODE_ID": "node_1"', f'"NODE_ID": "{node_id}"')
                cell["source"] = updated.splitlines(keepends=True)
                break
    return json.dumps(nb, indent=1, ensure_ascii=False) + "\n"


def push_to_account(
    creds: Dict[str, Any],
    bundle_zip: Path,
    run_immediately: bool = False,
    enable_gpu: bool = False,
) -> Dict[str, str]:
    if not NOTEBOOK_PATH.exists():
        raise FileNotFoundError(f"Notebook not found: {NOTEBOOK_PATH}")

    node_id = str(creds.get("node_id") or "node_1")
    with _KAGGLE_AUTH_LOCK:
        api, resolved_user = kaggle_fleet._authenticate_api(creds)
        if not resolved_user:
            raise RuntimeError(f"Could not resolve Kaggle username for {node_id}.")

        ds_slug = f"{resolved_user}/thousand-sunny-codebase"
        kernel_slug = f"{resolved_user}/thousand-sunny-universal-3-crew-gpu"

        tmp_root = Path(tempfile.mkdtemp(prefix=f"ts_kg_push_{node_id}_"))
        try:
            # 1. Push / update private codebase dataset (contains thousand_sunny, clipper, styles, campaigns, music, YOLO)
            ds_stage = tmp_root / "dataset"
            ds_stage.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bundle_zip, ds_stage / bundle_zip.name)
            ds_meta = {
                "title": "Thousand Sunny Codebase",
                "id": ds_slug,
                "licenses": [{"name": "CC0-1.0"}],
            }
            (ds_stage / "dataset-metadata.json").write_text(json.dumps(ds_meta, indent=2), encoding="utf-8")

            existing_ds = {str(d.ref) for d in (api.dataset_list(mine=True) or []) if d}
            if ds_slug in existing_ds:
                print(f"[{node_id}] Updating private dataset: {ds_slug}")
                api.dataset_create_version(
                    folder=str(ds_stage),
                    version_notes="Updated 3-crew codebase bundle (Luffy + Zoro + Sanji)",
                    quiet=False,
                    convert_to_csv=False,
                    dir_mode="skip",
                )
            else:
                print(f"[{node_id}] Creating private dataset: {ds_slug}")
                api.dataset_create_new(
                    folder=str(ds_stage),
                    public=False,
                    quiet=False,
                    convert_to_csv=False,
                    dir_mode="skip",
                )

            # 2. Push Universal Multi-Crew Notebook linked cleanly to the private dataset
            k_stage = tmp_root / "kernel"
            k_stage.mkdir(parents=True, exist_ok=True)
            nb_patched = _patch_notebook_node_id(NOTEBOOK_PATH.read_text(encoding="utf-8"), node_id)
            (k_stage / NOTEBOOK_PATH.name).write_text(nb_patched, encoding="utf-8")

            k_meta = {
                "id": kernel_slug,
                "title": "Thousand Sunny Universal 3-Crew GPU",
                "code_file": NOTEBOOK_PATH.name,
                "language": "python",
                "kernel_type": "notebook",
                "is_private": "true",
                "enable_gpu": "true" if enable_gpu else "false",
                "enable_tpu": "false",
                "enable_internet": "true",
                "dataset_sources": [ds_slug],
                "competition_sources": [],
                "kernel_sources": [],
                "model_sources": [],
            }
            (k_stage / "kernel-metadata.json").write_text(json.dumps(k_meta, indent=2), encoding="utf-8")

            print(f"[{node_id}] Pushing notebook {kernel_slug} (no_run={not run_immediately})...")
            resp = api.kernels_push(str(k_stage), no_run=(not run_immediately))
            url = getattr(resp, "url", None) or f"https://www.kaggle.com/code/{kernel_slug}"
            return {
                "node_id": node_id,
                "username": resolved_user,
                "dataset": ds_slug,
                "kernel": kernel_slug,
                "url": str(url),
            }
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)


def push_all_configured(run_immediately: bool = False, rebuild_bundle: bool = True, enable_gpu: bool = False) -> List[Dict[str, str]]:
    nodes = kaggle_fleet.get_pool_nodes()
    if not nodes:
        raise RuntimeError("No Kaggle accounts configured in .env (set KAGGLE_API_TOKEN or KAGGLE_NODE1/2/3_*).")

    if rebuild_bundle or not DEFAULT_BUNDLE_ZIP.exists():
        build_bundle(DEFAULT_BUNDLE_ZIP, dry_run=False)

    results = []
    for creds in nodes:
        results.append(push_to_account(creds, DEFAULT_BUNDLE_ZIP, run_immediately=run_immediately, enable_gpu=enable_gpu))
    return results


def main():
    parser = argparse.ArgumentParser(description="Push Universal 3-Crew Notebook + Private Dataset to configured Kaggle accounts")
    parser.add_argument("--run", action="store_true", help="Start executing notebook on Kaggle immediately (default saves version only)")
    parser.add_argument("--gpu", action="store_true", help="Request Kaggle T4 GPU (default is CPU mode)")
    parser.add_argument("--no-rebuild", action="store_true", help="Reuse existing temp/thousand_sunny_kaggle_bundle.zip if present")
    args = parser.parse_args()

    pushed = push_all_configured(run_immediately=args.run, rebuild_bundle=not args.no_rebuild, enable_gpu=args.gpu)
    print("\n" + "=" * 70)
    print(f"Pushed to {len(pushed)} configured Kaggle account(s):")
    for item in pushed:
        print(f" - [{item['node_id']}] {item['username']} | Dataset: {item['dataset']} | Notebook: {item['url']}")
    print("=" * 70)


if __name__ == "__main__":
    main()
