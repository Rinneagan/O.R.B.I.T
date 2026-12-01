"""Fetch official UCI source archives for the O.R.B.I.T. benchmark catalog."""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Dict, List


BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = BACKEND_DIR / "datasets" / "uci" / "benchmark_sources"
LICENSE = "CC BY 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"

DATASETS: List[Dict[str, str]] = [
    {
        "id": "505",
        "slug": "qsar_aquatic_toxicity",
        "name": "QSAR Aquatic Toxicity",
        "doi": "10.24432/C5SG7H",
        "citation": "Ballabio, D., Cassotti, M., Consonni, V., & Todeschini, R. (2014). QSAR aquatic toxicity [Dataset]. UCI Machine Learning Repository.",
        "kind": "chemical_historical",
        "source_url": "https://archive.ics.uci.edu/static/public/505/qsar+aquatic+toxicity.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/505/qsar+aquatic+toxicity",
        "local_source": "datasets/uci/qsar_aquatic_toxicity/source.zip",
        "notes": "546 historical compounds, eight descriptors, LC50 response; the supplied table has no compound identifiers, so use only for offline retrospective evaluation.",
    },
    {
        "id": "291",
        "slug": "airfoil_self_noise",
        "name": "Airfoil Self-Noise",
        "doi": "10.24432/C5VW2C",
        "citation": "Brooks, T., Pope, D., & Marcolini, M. (1989). Airfoil Self-Noise [Dataset]. UCI Machine Learning Repository.",
        "kind": "controlled_experiment",
        "source_url": "https://archive.ics.uci.edu/static/public/291/airfoil+self+noise.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/291/airfoil+self+noise",
        "notes": "NASA anechoic wind-tunnel measurements; use group-aware evaluation if related airfoil conditions are identified.",
    },
    {
        "id": "165",
        "slug": "concrete_compressive_strength",
        "name": "Concrete Compressive Strength",
        "doi": "10.24432/C5PK67",
        "citation": "Yeh, I. (1998). Concrete Compressive Strength [Dataset]. UCI Machine Learning Repository.",
        "kind": "mixture_experiment",
        "source_url": "https://archive.ics.uci.edu/static/public/165/concrete+compressive+strength.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/165/concrete+compressive+strength",
        "notes": "Mixture composition and curing age; initial audit found 25 exact duplicate rows, so prevent leakage across evaluation splits and verify feasible mixture constraints before replay.",
    },
    {
        "id": "243",
        "slug": "yacht_hydrodynamics",
        "name": "Yacht Hydrodynamics",
        "doi": "10.24432/C5XG7R",
        "citation": "Gerritsma, J., Onnink, R., & Versluis, A. (1981). Yacht Hydrodynamics [Dataset]. UCI Machine Learning Repository.",
        "kind": "controlled_experiment",
        "source_url": "https://archive.ics.uci.edu/static/public/243/yacht+hydrodynamics.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/243/yacht+hydrodynamics",
        "notes": "308 Delft towing-tank experiments; multiple measurements derive from a limited set of hull forms.",
    },
    {
        "id": "182",
        "slug": "concrete_slump_test",
        "name": "Concrete Slump Test",
        "doi": "10.24432/C5FG7D",
        "citation": "Yeh, I. (2007). Concrete Slump Test [Dataset]. UCI Machine Learning Repository.",
        "kind": "mixture_experiment",
        "source_url": "https://archive.ics.uci.edu/static/public/182/concrete+slump+test.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/182/concrete+slump+test",
        "notes": "103 mixture experiments with three outcomes; small sample size makes uncertainty reporting essential.",
    },
    {
        "id": "994",
        "slug": "micro_gas_turbine_energy",
        "name": "Micro Gas Turbine Electrical Energy Prediction",
        "doi": "10.24432/C58S4T",
        "citation": "Bielski, P., Kottonau, D., Bielski, P., & Bielski, P. (2024). Micro Gas Turbine Electrical Energy Prediction [Dataset]. UCI Machine Learning Repository.",
        "kind": "time_series",
        "source_url": "https://archive.ics.uci.edu/static/public/994/micro+gas+turbine+electrical+energy+prediction.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/994/micro+gas+turbine+electrical+energy+prediction",
        "notes": "Eight sequential runs with transient delays; preserve run boundaries and use the repository's recommended experiment splits.",
    },
    {
        "id": "294",
        "slug": "combined_cycle_power_plant",
        "name": "Combined Cycle Power Plant",
        "doi": "10.24432/C5002N",
        "citation": "Tfekci, P. & Kaya, H. (2014). Combined Cycle Power Plant [Dataset]. UCI Machine Learning Repository.",
        "kind": "operational_observations",
        "source_url": "https://archive.ics.uci.edu/static/public/294/combined+cycle+power+plant.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/294/combined+cycle+power+plant",
        "notes": "Hourly full-load operational observations over six years; initial audit found 41 exact duplicate rows. Not randomized process-design trials.",
    },
    {
        "id": "551",
        "slug": "gas_turbine_emissions",
        "name": "Gas Turbine CO and NOx Emission Data Set",
        "doi": "10.24432/C5WC95",
        "citation": "Gas Turbine CO and NOx Emission Data Set (2019). [Dataset]. UCI Machine Learning Repository.",
        "kind": "time_series",
        "source_url": "https://archive.ics.uci.edu/static/public/551/gas+turbine+co+and+nox+emission+data+set.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/551/gas+turbine+co+and+nox+emission+data+set",
        "notes": "Chronologically ordered hourly observations; follow the repository's first-three-years/last-two-years split.",
    },
    {
        "id": "106",
        "slug": "water_treatment_plant",
        "name": "Water Treatment Plant",
        "doi": "10.24432/C5FS4C",
        "citation": "Poch, M. (1993). Water Treatment Plant [Dataset]. UCI Machine Learning Repository.",
        "kind": "time_series",
        "source_url": "https://archive.ics.uci.edu/static/public/106/water+treatment+plant.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/106/water+treatment+plant",
        "notes": "Daily sensor measurements; UCI describes the task as clustering, not regression or process optimization. Initial audit found 591 '?' missing-value cells despite the repository page reporting none.",
    },
    {
        "id": "374",
        "slug": "appliances_energy_prediction",
        "name": "Appliances Energy Prediction",
        "doi": "10.24432/C5VC8G",
        "citation": "Candanedo, L. (2017). Appliances Energy Prediction [Dataset]. UCI Machine Learning Repository.",
        "kind": "time_series",
        "source_url": "https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip",
        "repository_url": "https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction",
        "notes": "Ten-minute observations over 4.5 months; preserve chronological order and avoid random row splits for temporal claims.",
    },
]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_extract(archive_path: Path, destination: Path) -> List[str]:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    written: List[str] = []
    with zipfile.ZipFile(str(archive_path)) as archive:
        corrupt_member = archive.testzip()
        if corrupt_member is not None:
            raise ValueError(f"Corrupt member in {archive_path}: {corrupt_member}")
        for member in archive.infolist():
            posix_name = member.filename.replace("\\", "/")
            posix_path = PurePosixPath(posix_name)
            windows_path = PureWindowsPath(member.filename)
            if (
                not posix_name
                or posix_path.is_absolute()
                or windows_path.is_absolute()
                or windows_path.drive
                or any(part in ("", ".", "..") for part in posix_path.parts)
            ):
                raise ValueError(f"Unsafe archive member path: {member.filename!r}")
            target = (root / Path(*posix_path.parts)).resolve()
            try:
                target.relative_to(root)
            except ValueError as error:
                raise ValueError(
                    f"Archive member escapes extraction directory: {member.filename!r}"
                ) from error
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            member_bytes = archive.read(member)
            if target.exists():
                if target.read_bytes() != member_bytes:
                    raise FileExistsError(
                        f"Refusing to overwrite modified extracted file {target}"
                    )
            else:
                target.write_bytes(member_bytes)
            written.append(PurePosixPath(*target.relative_to(root).parts).as_posix())
    return sorted(written)


def _download_archive(dataset: Dict[str, str], archive_path: Path) -> None:
    archive_path.parent.mkdir(parents=True, exist_ok=True)
    if archive_path.exists():
        with zipfile.ZipFile(str(archive_path)) as existing:
            corrupt_member = existing.testzip()
            if corrupt_member is not None:
                raise ValueError(
                    f"Existing archive {archive_path} is corrupt at {corrupt_member}; "
                    "move it aside before fetching again."
                )
        return

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=str(archive_path.parent), suffix=".download", delete=False
        ) as temp_file:
            temp_path = Path(temp_file.name)
            local_source = dataset.get("local_source")
            if local_source:
                source_path = BACKEND_DIR / local_source
                if not source_path.is_file():
                    raise FileNotFoundError(
                        f"Expected existing dataset source archive at {source_path}"
                    )
                shutil.copyfile(source_path, temp_path)
            else:
                request = urllib.request.Request(
                    dataset["source_url"],
                    headers={"User-Agent": "ORBIT-dataset-curator/1.0"},
                )
                with urllib.request.urlopen(request, timeout=60) as response:
                    with temp_path.open("wb") as output:
                        shutil.copyfileobj(response, output)
        with zipfile.ZipFile(str(temp_path)) as archive:
            corrupt_member = archive.testzip()
            if corrupt_member is not None:
                raise ValueError(f"Downloaded archive is corrupt at {corrupt_member}")
        os.replace(str(temp_path), str(archive_path))
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def fetch_datasets(output_dir: Path) -> Dict[str, object]:
    output_dir = output_dir.resolve()
    archive_dir = output_dir / "archives"
    extracted_dir = output_dir / "extracted"
    manifest_path = output_dir / "manifest.json"
    records = []

    for dataset in DATASETS:
        archive_path = archive_dir / f"{dataset['id']}_{dataset['slug']}.zip"
        extraction_path = extracted_dir / f"{dataset['id']}_{dataset['slug']}"
        _download_archive(dataset, archive_path)
        extracted_files = _safe_extract(archive_path, extraction_path)
        archive_relative = PurePosixPath(
            *archive_path.relative_to(output_dir).parts
        ).as_posix()
        extracted_relative = PurePosixPath(
            *extraction_path.relative_to(output_dir).parts
        ).as_posix()
        records.append(
            {
                **dataset,
                "repository_url": dataset["repository_url"],
                "license": LICENSE,
                "license_url": LICENSE_URL,
                "archive_path": archive_relative,
                "archive_sha256": _sha256(archive_path),
                "extracted_path": extracted_relative,
                "extracted_files": extracted_files,
            }
        )
        records[-1].pop("local_source", None)

    manifest = {
        "catalog_title": "O.R.B.I.T. UCI benchmark source archives",
        "catalog_version": 1,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(),
        "important_usage_note": (
            "These independent historical datasets are for documented offline "
            "prediction or replay evaluation. They are not pooled training data "
            "for a global optimizer and do not establish prospective laboratory gains."
        ),
        "datasets": records,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    temp_manifest = manifest_path.with_suffix(".json.tmp")
    temp_manifest.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    os.replace(str(temp_manifest), str(manifest_path))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()
    manifest = fetch_datasets(args.output_dir)
    for dataset in manifest["datasets"]:
        print(
            f"UCI {dataset['id']}: {dataset['name']} "
            f"sha256={dataset['archive_sha256']} "
            f"files={len(dataset['extracted_files'])}"
        )
    print(f"Manifest: {args.output_dir.resolve() / 'manifest.json'}")


if __name__ == "__main__":
    main()
