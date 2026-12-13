"""
Kaggle 3-Account Universal GPU Pool Fleet Manager
=================================================
Manages up to 3 independent Kaggle accounts via the official Kaggle API as a
shared Universal Multi-Crew GPU Pool so EVERY account can execute any crew mate:
  1. luffy -> Anime Reels / Shorts (LuffyAnimeEngine via luffy_agent self-heal)
  2. zoro  -> Live Streamer Clips  (ZoroStreamEngine with built-in self-heal)
  3. sanji -> Podcasts & Whop      (SanjiPodcastEngine with built-in self-heal)

Environment configuration (.env):
  Universal Pool Nodes (recommended):
    - KAGGLE_NODE1_API_TOKEN (or KAGGLE_NODE1_USERNAME + KAGGLE_NODE1_KEY), KAGGLE_NODE1_KERNEL_ID
    - KAGGLE_NODE2_API_TOKEN (or KAGGLE_NODE2_USERNAME + KAGGLE_NODE2_KEY), KAGGLE_NODE2_KERNEL_ID
    - KAGGLE_NODE3_API_TOKEN (or KAGGLE_NODE3_USERNAME + KAGGLE_NODE3_KEY), KAGGLE_NODE3_KERNEL_ID
    - KAGGLE_MAX_CONCURRENT_PER_ACCOUNT (default 1; set 2 to allow 2 batch GPUs per account)

  Legacy crew-specific vars remain 100% supported as fallback for node_1..node_3:
    - KAGGLE_LUFFY_* / KAGGLE_ZORO_* / KAGGLE_SANJI_* / KAGGLE_*
"""

import json
import os
import shutil
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Tuple


PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
KAGGLE_WORKERS_DIR = PROJECT_ROOT / "kaggle_workers"
STAGING_ROOT = PROJECT_ROOT / "temp" / "kaggle_staging"

_KAGGLE_AUTH_LOCK = threading.Lock()
_KAGGLE_POOL_LOCK = threading.Lock()


CREW_DEFAULTS = {
    "luffy": {
        "worker_dir": "luffy",
        "code_file": "luffy_worker.py",
        "default_slug_suffix": "going-merry-luffy-anime",
        "title": "Going Merry Luffy Anime GPU Worker",
    },
    "zoro": {
        "worker_dir": "zoro",
        "code_file": "zoro_worker.py",
        "default_slug_suffix": "going-merry-zoro-stream",
        "title": "Going Merry Zoro Stream GPU Worker",
    },
    "sanji": {
        "worker_dir": "sanji",
        "code_file": "sanji_worker.py",
        "default_slug_suffix": "going-merry-sanji-podcast",
        "title": "Going Merry Sanji Podcast Whop GPU Worker",
    },
}

POOL_NODE_FALLBACKS = (
    ("node_1", ("KAGGLE_NODE1", "KAGGLE_NODE_1", "KAGGLE_LUFFY")),
    ("node_2", ("KAGGLE_NODE2", "KAGGLE_NODE_2", "KAGGLE_ZORO")),
    ("node_3", ("KAGGLE_NODE3", "KAGGLE_NODE_3", "KAGGLE_SANJI")),
)

UNIVERSAL_SPEC = {
    "worker_dir": "universal",
    "code_file": "universal_worker.py",
    "default_slug_suffix": "going-merry-universal-3-crew-cpu",
    "title": "Going Merry Universal 3-Crew CPU",
}


KAGGLE_REST_BASE = "https://api.kaggle.com/v1"


class _KaggleBearerRestClient:
    """
    Lightweight Kaggle API v1 client using `Authorization: Bearer <KGAT_...>`
    so modern Kaggle API tokens work uniformly on Python 3.10+ (Docker & Windows)
    without requiring `kaggle.json` or Python 3.11+ `kagglesdk`.
    """

    def __init__(self, token: str, username: str = ""):
        self.token = (token or "").strip()
        self.username = (username or "").strip()
        self.config_values: Dict[str, str] = {}
        self.CONFIG_NAME_USER = "username"

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "User-Agent": "GoingMerry/2.0",
        }

    def authenticate(self) -> None:
        import requests
        res = requests.post(
            f"{KAGGLE_REST_BASE}/security.OAuthService/IntrospectToken",
            headers=self._headers(),
            json={"token": self.token},
            timeout=15,
        )
        res.raise_for_status()
        data = res.json() if res.content else {}
        if not data.get("active"):
            raise RuntimeError("Kaggle API token is inactive or expired.")
        resolved = (data.get("username") or self.username or "").strip()
        if not resolved:
            raise RuntimeError("Could not resolve Kaggle username from API token.")
        self.username = resolved
        self.config_values[self.CONFIG_NAME_USER] = resolved

    @staticmethod
    def _split_slug(slug: str) -> Tuple[str, str]:
        parts = [p.strip() for p in str(slug or "").split("/") if p.strip()]
        if len(parts) >= 2:
            return parts[0], parts[1]
        raise ValueError(f"Expected '<owner>/<kernel-slug>', got '{slug}'")

    @staticmethod
    def _as_bool(val: Any, default: bool = False) -> bool:
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            return val.strip().lower() in ("1", "true", "yes")
        return default

    def kernels_status(self, slug: str) -> Dict[str, Any]:
        import requests
        owner, kslug = self._split_slug(slug)
        res = requests.post(
            f"{KAGGLE_REST_BASE}/kernels.KernelsApiService/GetKernelSessionStatus",
            headers=self._headers(),
            json={"userName": owner, "kernelSlug": kslug},
            timeout=20,
        )
        res.raise_for_status()
        return res.json() if res.content else {}

    def kernels_push(self, folder: str, no_run: bool = False) -> Dict[str, Any]:
        import requests
        folder_p = Path(folder)
        meta = json.loads((folder_p / "kernel-metadata.json").read_text(encoding="utf-8"))
        code_file = folder_p / str(meta.get("code_file") or "")
        script_body = code_file.read_text(encoding="utf-8")
        ktype = str(meta.get("kernel_type") or "script")
        if ktype == "notebook":
            nb = json.loads(script_body)
            for cell in nb.get("cells", []):
                if cell.get("cell_type") == "code":
                    cell["outputs"] = []
                if isinstance(cell.get("source"), list):
                    cell["source"] = "".join(cell["source"])
            script_body = json.dumps(nb)

        payload: Dict[str, Any] = {
            "slug": meta.get("id"),
            "newTitle": meta.get("title"),
            "text": script_body,
            "language": meta.get("language", "python"),
            "kernelType": ktype,
            "isPrivate": self._as_bool(meta.get("is_private"), True),
            "enableGpu": self._as_bool(meta.get("enable_gpu"), False),
            "enableTpu": self._as_bool(meta.get("enable_tpu"), False),
            "enableInternet": self._as_bool(meta.get("enable_internet"), True),
            "datasetDataSources": meta.get("dataset_sources") or [],
            "competitionDataSources": meta.get("competition_sources") or [],
            "kernelDataSources": meta.get("kernel_sources") or [],
            "modelDataSources": meta.get("model_sources") or [],
            "categoryIds": meta.get("keywords") or [],
        }
        if no_run:
            payload["kernelExecutionType"] = "QUICK_SAVE"

        res = requests.post(
            f"{KAGGLE_REST_BASE}/kernels.KernelsApiService/SaveKernel",
            headers=self._headers(),
            json=payload,
            timeout=45,
        )
        if not res.ok:
            raise RuntimeError(f"Kaggle SaveKernel HTTP {res.status_code}: {res.text[:300]}")
        return res.json() if res.content else {}

    def kernels_output(self, slug: str, path: str) -> Tuple[List[str], str]:
        import requests
        owner, kslug = self._split_slug(slug)
        out_root = Path(path)
        out_root.mkdir(parents=True, exist_ok=True)
        out_files: List[str] = []
        page_token = None
        while True:
            body: Dict[str, Any] = {"userName": owner, "kernelSlug": kslug, "pageSize": 50}
            if page_token:
                body["pageToken"] = page_token
            res = requests.post(
                f"{KAGGLE_REST_BASE}/kernels.KernelsApiService/ListKernelSessionOutput",
                headers=self._headers(),
                json=body,
                timeout=30,
            )
            res.raise_for_status()
            data = res.json() if res.content else {}
            for item in data.get("files") or []:
                fname = Path(str(item.get("fileName") or item.get("file_name") or "")).name
                url = item.get("url")
                if not fname or not url:
                    continue
                target = out_root / fname
                with requests.get(url, stream=True, timeout=300) as dl:
                    dl.raise_for_status()
                    with open(target, "wb") as f:
                        for chunk in dl.iter_content(chunk_size=65536):
                            if chunk:
                                f.write(chunk)
                out_files.append(str(target))
            page_token = data.get("nextPageToken")
            if not page_token:
                break
        return out_files, ""


def resolve_crew_for_content_type(content_type: str) -> str:
    ct = (content_type or "").lower().strip()
    if ct in ("anime", "luffy", "luffy_anime", "follow_telegram"):
        return "luffy"
    if ct in ("livestream", "stream", "zoro", "zoro_stream", "follow_influencer"):
        return "zoro"
    return "sanji"


class KaggleFleetManager:
    """Authenticates and dispatches GPU kernel runs across up to 3 Kaggle pool accounts."""

    def __init__(self):
        self.master_url = (
            os.getenv("AWS_MASTER_URL")
            or os.getenv("PUBLIC_MASTER_URL")
            or "https://app.sarkaricalc.me"
        ).rstrip("/")
        self.cluster_token = os.getenv("CLUSTER_SECRET_TOKEN", "going_merry_gpu_secret_2026")

    def _read_creds_for_prefixes(self, label: str, prefixes: tuple, default_suffix: str) -> Dict[str, Any]:
        token = ""
        username = ""
        key = ""
        kernel_id = ""
        has_dedicated = False

        for pfx in prefixes:
            t = (os.getenv(f"{pfx}_API_TOKEN") or "").strip()
            u = (os.getenv(f"{pfx}_USERNAME") or "").strip()
            k = (os.getenv(f"{pfx}_KEY") or "").strip()
            kid = (os.getenv(f"{pfx}_KERNEL_ID") or "").strip()
            if t or (u and k):
                token = t
                username = u
                key = k
                kernel_id = kid or kernel_id
                has_dedicated = True
                break
            if kid and not kernel_id:
                kernel_id = kid

        if not has_dedicated:
            token = (os.getenv("KAGGLE_API_TOKEN") or "").strip()
            username = (os.getenv("KAGGLE_USERNAME") or "").strip()
            key = (os.getenv("KAGGLE_KEY") or "").strip()

        configured = bool(token or (username and key))
        fingerprint = token if token else (f"{username}:{key}" if (username and key) else "")
        return {
            "label": label,
            "crew": label,
            "node_id": label,
            "token": token,
            "username": username,
            "key": key,
            "kernel_id": kernel_id,
            "default_slug_suffix": default_suffix,
            "configured": configured,
            "dedicated_account": has_dedicated,
            "fingerprint": fingerprint,
        }

    def get_crew_credentials(self, crew: str) -> Dict[str, Any]:
        c = crew.lower().strip()
        spec = CREW_DEFAULTS.get(c, UNIVERSAL_SPEC)
        return self._read_creds_for_prefixes(c, (f"KAGGLE_{c.upper()}",), spec["default_slug_suffix"])

    def get_pool_nodes(self) -> List[Dict[str, Any]]:
        """Returns configured pool nodes (`node_1`..`node_3`), deduplicated by account credentials."""
        nodes: List[Dict[str, Any]] = []
        seen_fp = set()
        for node_id, prefixes in POOL_NODE_FALLBACKS:
            creds = self._read_creds_for_prefixes(node_id, prefixes, UNIVERSAL_SPEC["default_slug_suffix"])
            if not creds["configured"]:
                continue
            fp = creds["fingerprint"]
            if fp and fp in seen_fp:
                continue
            if fp:
                seen_fp.add(fp)
            nodes.append(creds)
        return nodes

    def get_pool_summary(self) -> List[Dict[str, Any]]:
        """Returns detailed runtime load summary for each pool node (`node_1`..`node_3`)."""
        active_counts = self._get_active_job_counts_by_account()
        summary = []
        for node_id, prefixes in POOL_NODE_FALLBACKS:
            creds = self._read_creds_for_prefixes(node_id, prefixes, UNIVERSAL_SPEC["default_slug_suffix"])
            acct_label = creds["username"] or node_id
            slug = creds["kernel_id"] or f"{creds['username'] or '<username>'}/{UNIVERSAL_SPEC['default_slug_suffix']}"
            summary.append({
                "node_id": node_id,
                "configured": creds["configured"],
                "dedicated_account": creds["dedicated_account"],
                "username": acct_label if creds["configured"] else "not_configured",
                "kernel_id": slug,
                "active_jobs": active_counts.get(acct_label, 0) + active_counts.get(node_id, 0),
                "universal_worker_ready": (KAGGLE_WORKERS_DIR / "universal" / "universal_worker.py").exists(),
            })
        return summary

    def get_fleet_summary(self) -> Dict[str, Any]:
        """
        Returns safe status summary keyed by `luffy`, `zoro`, `sanji` (preserving
        dashboard UI pill rendering) backed by the pool configuration.
        """
        pool_nodes = self.get_pool_nodes()
        pool_configured = len(pool_nodes) > 0
        summary = {}
        for crew in ("luffy", "zoro", "sanji"):
            creds = self.get_crew_credentials(crew)
            worker_path = KAGGLE_WORKERS_DIR / CREW_DEFAULTS[crew]["worker_dir"] / CREW_DEFAULTS[crew]["code_file"]
            univ_path = KAGGLE_WORKERS_DIR / UNIVERSAL_SPEC["worker_dir"] / UNIVERSAL_SPEC["code_file"]
            is_conf = creds["configured"] or pool_configured
            summary[crew] = {
                "crew": crew,
                "configured": is_conf,
                "dedicated_account": creds["dedicated_account"],
                "pool_accounts": len(pool_nodes),
                "username": creds["username"] or (f"pool({len(pool_nodes)})" if pool_configured else "not_configured"),
                "kernel_id": creds["kernel_id"] or f"<username>/{UNIVERSAL_SPEC['default_slug_suffix']}",
                "worker_ready": worker_path.exists() or univ_path.exists(),
            }
        return summary

    def _authenticate_api(self, creds: Dict[str, Any]):
        """
        Thread-safely authenticates a Kaggle client using node/crew credentials.
        Supports modern Bearer `KGAT_...` tokens natively across Python 3.10+
        and legacy `KAGGLE_USERNAME` + `KAGGLE_KEY` via KaggleApi.
        Must be called while holding _KAGGLE_AUTH_LOCK.
        """
        token = (creds.get("token") or "").strip()
        if token.startswith("KGAT_"):
            rest = _KaggleBearerRestClient(token=token, username=creds.get("username", ""))
            rest.authenticate()
            return rest, rest.username

        from kaggle.api.kaggle_api_extended import KaggleApi

        saved_env = {
            k: os.environ.get(k)
            for k in ("KAGGLE_API_TOKEN", "KAGGLE_USERNAME", "KAGGLE_KEY")
        }
        try:
            for k in saved_env:
                os.environ.pop(k, None)

            if token:
                os.environ["KAGGLE_API_TOKEN"] = token
            if creds["username"] and creds["key"]:
                os.environ["KAGGLE_USERNAME"] = creds["username"]
                os.environ["KAGGLE_KEY"] = creds["key"]

            api = KaggleApi()
            api.authenticate()
            resolved_user = (
                creds["username"]
                or api.config_values.get(api.CONFIG_NAME_USER, "")
                or ""
            )
            return api, resolved_user
        except OSError:
            if token:
                rest = _KaggleBearerRestClient(token=token, username=creds.get("username", ""))
                rest.authenticate()
                return rest, rest.username
            raise
        finally:
            for k, old_v in saved_env.items():
                if old_v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = old_v

    def _get_active_job_counts_by_account(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        try:
            from web_app.models import KaggleJob
            active = KaggleJob.query.filter(KaggleJob.status.in_(["pushed", "running"])).all()
            for j in active:
                acct = (j.kaggle_account or "").strip()
                if acct:
                    counts[acct] = counts.get(acct, 0) + 1
        except Exception:
            pass
        return counts

    def _select_idle_pool_node(self, crew_norm: str, use_pool: bool) -> Tuple[Optional[Dict[str, Any]], int, bool]:
        """
        Returns (chosen_creds, active_jobs_on_chosen, all_busy_flag).
        """
        max_per_acct = max(1, min(2, int(os.getenv("KAGGLE_MAX_CONCURRENT_PER_ACCOUNT", "1"))))
        active_counts = self._get_active_job_counts_by_account()

        candidates = self.get_pool_nodes() if use_pool else []
        if not candidates:
            crew_c = self.get_crew_credentials(crew_norm)
            if crew_c["configured"]:
                candidates = [crew_c]

        if not candidates:
            return None, 0, False

        scored = []
        for idx, c in enumerate(candidates):
            acct_key = c["username"] or c["node_id"]
            load = active_counts.get(acct_key, 0) + active_counts.get(c["node_id"], 0)
            scored.append((load, idx, c))
        scored.sort(key=lambda item: (item[0], item[1]))

        best_load, _, best_creds = scored[0]
        if best_load >= max_per_acct:
            return best_creds, best_load, True
        return best_creds, best_load, False

    def dispatch_job(
        self,
        crew: str,
        account_persona,
        job_params: Dict[str, Any],
        db_session,
        poll_async: bool = True,
        use_pool: bool = True,
    ) -> Dict[str, Any]:
        """
        Creates a KaggleJob record and pushes the Universal Multi-Crew GPU worker (or
        fallback crew worker) to the least-loaded idle Kaggle account. If all accounts
        already hit concurrency limit, leaves the job cleanly in `status='queued'`
        so any running Kaggle worker or backfill sweep picks it up via /api/kaggle/claim-next.
        """
        from web_app.models import KaggleJob

        crew_norm = crew.lower().strip()
        if crew_norm not in CREW_DEFAULTS:
            raise ValueError(f"Unsupported crew '{crew}'. Expected luffy, zoro, or sanji.")

        job_id = f"kg_{crew_norm}_{uuid.uuid4().hex[:8]}"
        creds, _, all_busy = self._select_idle_pool_node(crew_norm, use_pool=use_pool)

        univ_dir = KAGGLE_WORKERS_DIR / UNIVERSAL_SPEC["worker_dir"]
        use_universal = bool(use_pool and (univ_dir / UNIVERSAL_SPEC["code_file"]).exists())
        spec = UNIVERSAL_SPEC if use_universal else CREW_DEFAULTS[crew_norm]

        worker_payload = {
            "job_id": job_id,
            "crew": crew_norm,
            "node_id": (creds or {}).get("node_id") or crew_norm,
            "account_id": account_persona.id,
            "account_name": account_persona.name or account_persona.username,
            "aws_master_url": self.master_url,
            "cluster_token": self.cluster_token,
            "anime_source_url_template": os.getenv("ANIME_SOURCE_URL_TEMPLATE", "") or os.getenv("ANIME_SOURCE_API_URL", ""),
            "anime_source_cmd_template": os.getenv("ANIME_SOURCE_CMD_TEMPLATE", ""),
            **job_params,
        }

        acct_label = (creds or {}).get("username") or (creds or {}).get("node_id") or "unconfigured"
        job_row = KaggleJob(
            job_id=job_id,
            account_persona_id=account_persona.id,
            crew=crew_norm,
            kaggle_account=acct_label if creds else "unconfigured",
            kaggle_kernel_slug=(creds or {}).get("kernel_id", ""),
            payload_json=json.dumps(worker_payload, ensure_ascii=False),
            status="queued",
            stage_message="Queued in Universal GPU Pool...",
        )
        db_session.add(job_row)
        db_session.commit()

        if not creds or not creds["configured"]:
            job_row.status = "failed"
            job_row.error_msg = (
                "No Kaggle GPU accounts configured. Set KAGGLE_NODE1/2/3_* or KAGGLE_LUFFY/ZORO/SANJI_* in .env."
            )
            job_row.stage_message = "Missing Kaggle API credentials"
            db_session.commit()
            return {"success": False, "job": job_row.to_dict(), "message": job_row.error_msg}

        if all_busy:
            job_row.status = "queued"
            job_row.stage_message = "All configured Kaggle GPU nodes busy; queued for idle worker claim."
            db_session.commit()
            return {
                "success": True,
                "queued": True,
                "job": job_row.to_dict(),
                "message": f"Queued {crew_norm.upper()} job ({job_id}); will execute automatically on next free Kaggle node.",
            }

        return self._push_job_to_node(job_row, creds, spec, worker_payload, db_session, poll_async=poll_async)

    def _push_job_to_node(
        self,
        job_row,
        creds: Dict[str, Any],
        spec: Dict[str, str],
        worker_payload: Dict[str, Any],
        db_session,
        poll_async: bool = True,
    ) -> Dict[str, Any]:
        src_dir = KAGGLE_WORKERS_DIR / spec["worker_dir"]
        if not src_dir.exists():
            job_row.status = "failed"
            job_row.error_msg = f"Worker directory missing: {src_dir}"
            db_session.commit()
            return {"success": False, "job": job_row.to_dict(), "message": job_row.error_msg}

        STAGING_ROOT.mkdir(parents=True, exist_ok=True)
        stage_dir = STAGING_ROOT / job_row.job_id
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)
        shutil.copytree(src_dir, stage_dir)

        try:
            with _KAGGLE_AUTH_LOCK:
                api, resolved_user = self._authenticate_api(creds)
                suffix = creds.get("default_slug_suffix") or spec["default_slug_suffix"]
                slug = creds.get("kernel_id") or f"{resolved_user}/{suffix}"
                if "/" not in slug and resolved_user:
                    slug = f"{resolved_user}/{slug}"

                meta_path = stage_dir / "kernel-metadata.json"
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                use_gpu = os.getenv("KAGGLE_ENABLE_GPU", "false").strip().lower() in ("1", "true", "yes")
                meta["id"] = slug
                meta["title"] = spec["title"]
                meta["code_file"] = spec["code_file"]
                meta["enable_gpu"] = "true" if use_gpu else "false"
                meta["enable_tpu"] = "false"
                meta["enable_internet"] = "true"
                meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

                worker_payload["compute_mode"] = "gpu" if use_gpu else "cpu"
                worker_file = stage_dir / spec["code_file"]
                code_text = worker_file.read_text(encoding="utf-8")
                encoded_cfg = json.dumps(worker_payload, ensure_ascii=False)
                code_text = code_text.replace(
                    "__BOOTSTRAP_CONFIG_JSON__",
                    encoded_cfg.replace("\\", "\\\\").replace('"""', '\\"\\"\\"'),
                )
                worker_file.write_text(code_text, encoding="utf-8")

                push_resp = api.kernels_push(str(stage_dir))
                if isinstance(push_resp, dict):
                    returned_ref = push_resp.get("ref") or ""
                    if isinstance(returned_ref, str) and "/" in returned_ref:
                        slug = returned_ref.strip()
                else:
                    returned_ref = getattr(push_resp, "ref", None)
                    if isinstance(returned_ref, str) and "/" in returned_ref:
                        slug = returned_ref.strip()

            accel_label = "T4 GPU" if use_gpu else "CPU"
            job_row.kaggle_account = resolved_user or creds.get("node_id") or job_row.kaggle_account
            job_row.kaggle_kernel_slug = slug
            job_row.status = "pushed"
            job_row.error_msg = ""
            job_row.stage_message = f"Pushed {job_row.crew.upper()} to Kaggle {accel_label} ({slug})"
            job_row.updated_at = datetime.utcnow()
            db_session.commit()

            if poll_async:
                self._start_background_monitor(job_row.job_id, creds, slug)

            return {
                "success": True,
                "job": job_row.to_dict(),
                "message": f"Dispatched {job_row.crew.upper()} to Kaggle {accel_label} node ({slug})",
            }
        except Exception as exc:
            job_row.status = "failed"
            job_row.error_msg = str(exc)
            job_row.stage_message = f"Kaggle push error: {exc}"
            job_row.updated_at = datetime.utcnow()
            db_session.commit()
            return {"success": False, "job": job_row.to_dict(), "message": str(exc)}
        finally:
            shutil.rmtree(stage_dir, ignore_errors=True)

    def claim_next_queued_job(self, node_id: str, crew_filter: str = "", db_session=None) -> Optional[Dict[str, Any]]:
        """
        Thread-safely claims the oldest `status='queued'` KaggleJob for a live
        Universal Kaggle GPU node polling `/api/kaggle/claim-next`.
        """
        from web_app.app import db as default_db
        from web_app.models import KaggleJob

        sess = db_session or default_db.session
        with _KAGGLE_POOL_LOCK:
            q = KaggleJob.query.filter_by(status="queued")
            if crew_filter in ("luffy", "zoro", "sanji"):
                q = q.filter_by(crew=crew_filter)

            job = q.order_by(KaggleJob.created_at.asc()).first()
            if not job:
                return None

            job.status = "running"
            job.kaggle_account = node_id
            job.stage_message = f"Claimed by Kaggle Universal GPU node ({node_id})"
            job.updated_at = datetime.utcnow()
            sess.commit()

            payload = json.loads(job.payload_json or "{}")
            payload["job_id"] = job.job_id
            payload["crew"] = job.crew
            payload["node_id"] = node_id
            return {
                "job_id": job.job_id,
                "crew": job.crew,
                "payload": payload,
            }

    def dispatch_next_queued_if_idle(self) -> Optional[Dict[str, Any]]:
        """Backfills the oldest queued KaggleJob onto a free pool node if any node is idle."""
        try:
            from web_app.app import app, db
            from web_app.models import KaggleJob

            with app.app_context():
                with _KAGGLE_POOL_LOCK:
                    queued_job = (
                        KaggleJob.query
                        .filter_by(status="queued")
                        .order_by(KaggleJob.created_at.asc())
                        .first()
                    )
                    if not queued_job:
                        return None
                    creds, _, all_busy = self._select_idle_pool_node(queued_job.crew, use_pool=True)
                    if not creds or all_busy:
                        return None
                    queued_job.status = "pushed"
                    queued_job.kaggle_account = creds.get("username") or creds.get("node_id") or queued_job.kaggle_account
                    queued_job.stage_message = "Backfilling queued job onto free Kaggle GPU node..."
                    queued_job.updated_at = datetime.utcnow()
                    db.session.commit()
                    job_id = queued_job.job_id

                queued_job = KaggleJob.query.filter_by(job_id=job_id).first()
                univ_dir = KAGGLE_WORKERS_DIR / UNIVERSAL_SPEC["worker_dir"]
                spec = UNIVERSAL_SPEC if (univ_dir / UNIVERSAL_SPEC["code_file"]).exists() else CREW_DEFAULTS[queued_job.crew]
                payload = json.loads(queued_job.payload_json or "{}")
                payload["node_id"] = creds.get("node_id") or queued_job.crew
                return self._push_job_to_node(queued_job, creds, spec, payload, db.session, poll_async=True)
        except Exception as exc:
            print(f"[KAGGLE_FLEET] Backfill check notice: {exc}")
            return None

    def _sync_kernel_status_once(self, job, creds: Dict[str, Any], slug: str, db_session) -> bool:
        """
        Polls Kaggle status for a single job and handles running/complete/error
        transitions identically across background monitors and restart reconciliation.
        Returns True if terminal state reached (or job already finalized), False to keep polling.
        """
        from web_app.models import Clip

        if not job or job.status in ("rendered", "uploaded", "failed"):
            return True

        try:
            with _KAGGLE_AUTH_LOCK:
                api, _ = self._authenticate_api(creds)
                status_obj = api.kernels_status(slug)
            status_str = str(status_obj).lower()
        except Exception as exc:
            print(f"[KAGGLE_FLEET] Status poll notice for {job.job_id}: {exc}")
            return False

        now_utc = datetime.utcnow()
        if "running" in status_str:
            if job.status != "running":
                job.status = "running"
                job.stage_message = "Kaggle worker rendering..."
                job.updated_at = now_utc
                db_session.commit()
            return False

        if "complete" in status_str:
            time.sleep(3)
            db_session.refresh(job)
            if job.status in ("rendered", "uploaded"):
                return True
            out_dir = PROJECT_ROOT / "output" / "kaggle" / (job.account_persona_id or "default") / job.job_id
            out_dir.mkdir(parents=True, exist_ok=True)
            try:
                with _KAGGLE_AUTH_LOCK:
                    api, _ = self._authenticate_api(creds)
                    api.kernels_output(slug, path=str(out_dir))
                mp4s = sorted(out_dir.rglob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
                if mp4s:
                    from web_app.models import AccountPersona
                    from web_app.routes.kaggle_bridge import finalize_delivered_clip

                    chosen = mp4s[0]
                    persona = AccountPersona.query.filter_by(id=job.account_persona_id).first()
                    payload = {}
                    try:
                        payload = json.loads(job.payload_json or "{}")
                    except Exception:
                        pass
                    base_title = f"[{job.crew.upper()}] {chosen.stem}"
                    clip = Clip.query.filter_by(kaggle_job_id=job.job_id).first()
                    if not clip:
                        clip = Clip(
                            user_id=persona.user_id if persona else 1,
                            account_persona_id=job.account_persona_id,
                            source_url=payload.get("streamer_url") or payload.get("podcast_url") or f"kaggle://{slug}",
                            clip_path=str(chosen),
                            title=base_title,
                            status="ready",
                            platform=payload.get("target_platform") or "all",
                            crew=job.crew,
                            kaggle_job_id=job.job_id,
                        )
                        db_session.add(clip)
                        db_session.flush()
                    fin = finalize_delivered_clip(
                        clip=clip,
                        persona=persona,
                        video_path=chosen,
                        base_title=base_title,
                        crew=job.crew,
                        source_url=clip.source_url,
                        whop_campaign=payload.get("whop_campaign"),
                        extra_meta=payload,
                    )
                    drive_info = fin.get("drive") or {}
                    job.status = "rendered"
                    job.output_video_path = str(chosen)
                    job.stage_message = (
                        f"Saved to Google Drive ({chosen.name})" if drive_info.get("uploaded_to_drive")
                        else f"Pulled deliverable from Kaggle API ({chosen.name})"
                    )
                    job.completed_at = now_utc
                    job.updated_at = now_utc
                    if persona and job.crew == "luffy" and persona.anime_mode == "sequential":
                        ep_done = payload.get("episode_num")
                        if ep_done is not None:
                            persona.anime_episode_cursor = max(int(persona.anime_episode_cursor or 0), int(ep_done))
                    db_session.commit()
                else:
                    job.status = "failed"
                    job.error_msg = "Kaggle kernel completed but produced no MP4 output."
                    job.updated_at = now_utc
                    db_session.commit()
            except Exception as pull_err:
                job.status = "failed"
                job.error_msg = f"Kaggle output pull failed: {pull_err}"
                job.updated_at = now_utc
                db_session.commit()
            return True

        if "error" in status_str or "cancel" in status_str:
            job.status = "failed"
            job.error_msg = f"Kaggle kernel status: {status_obj}"
            job.stage_message = "Kaggle worker execution failed"
            job.updated_at = now_utc
            db_session.commit()
            return True

        return False

    def _find_creds_for_job(self, job) -> Optional[Dict[str, Any]]:
        payload = {}
        try:
            payload = json.loads(job.payload_json or "{}")
        except Exception:
            pass
        node_id = (payload.get("node_id") or "").strip()
        acct = (job.kaggle_account or "").strip()
        for c in self.get_pool_nodes():
            if acct and (c.get("username") == acct or c.get("node_id") == acct):
                return c
            if node_id and c.get("node_id") == node_id:
                return c
        c = self.get_crew_credentials(job.crew)
        if c.get("configured"):
            return c
        pool = self.get_pool_nodes()
        return pool[0] if pool else None

    def reconcile_in_flight_jobs(self, max_age_minutes: int = 120) -> int:
        """Polls pushed/running KaggleJobs (e.g. after container restart) and drains queued backfill."""
        handled = 0
        try:
            from datetime import timedelta
            from web_app.app import app, db
            from web_app.models import KaggleJob

            with app.app_context():
                active = KaggleJob.query.filter(KaggleJob.status.in_(["pushed", "running"])).all()
                now_utc = datetime.utcnow()
                for job in active:
                    if job.updated_at and (now_utc - job.updated_at) > timedelta(minutes=max_age_minutes):
                        job.status = "failed"
                        job.error_msg = f"Timed out after {max_age_minutes}m without worker delivery."
                        job.stage_message = "Kaggle job timed out"
                        job.updated_at = now_utc
                        db.session.commit()
                        handled += 1
                        continue
                    slug = (job.kaggle_kernel_slug or "").strip()
                    creds = self._find_creds_for_job(job)
                    if slug and creds and self._sync_kernel_status_once(job, creds, slug, db.session):
                        handled += 1

            self.dispatch_next_queued_if_idle()
        except Exception as exc:
            print(f"[KAGGLE_FLEET] Reconcile notice: {exc}")
        return handled

    def _start_background_monitor(self, job_id: str, creds: Dict[str, Any], slug: str):
        """
        Polls Kaggle kernel status in background. Downloads fallback output if needed
        and triggers queued pool backfill when the node becomes free.
        """
        def _monitor():
            from web_app.app import app, db
            from web_app.models import KaggleJob

            deadline = time.time() + (90 * 60)
            while time.time() < deadline:
                time.sleep(25)
                with app.app_context():
                    job = KaggleJob.query.filter_by(job_id=job_id).first()
                    if self._sync_kernel_status_once(job, creds, slug, db.session):
                        break

            # Once kernel slot finishes or fails, backfill next queued job if another node isn't polling
            self.dispatch_next_queued_if_idle()

        t = threading.Thread(target=_monitor, daemon=True)
        t.start()


kaggle_fleet = KaggleFleetManager()
