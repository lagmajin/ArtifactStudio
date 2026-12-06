"""Download the pinned 1K Poly Haven glTF fixtures and hash their inputs."""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
RESOLUTION = "1k"
ASSETS = (
    {
        "id": "mid_century_lounge_chair",
        "author": "Kuutti Siitonen",
        "page": "https://polyhaven.com/a/mid_century_lounge_chair",
    },
    {
        "id": "portable_generator",
        "author": "James Ray Cock",
        "page": "https://polyhaven.com/a/portable_generator",
    },
)


def read_url(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "ArtifactStudio-test-fixture/1.0"})
    with urlopen(request, timeout=60) as response:
        return response.read()


def save_asset_file(url: str, target: Path, expected_md5: str) -> dict[str, object]:
    payload = read_url(url)
    md5 = hashlib.md5(payload).hexdigest()
    if md5.lower() != expected_md5.lower():
        raise RuntimeError(f"MD5 mismatch for {url}: expected {expected_md5}, got {md5}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return {
        "path": target.relative_to(ROOT).as_posix(),
        "url": url,
        "bytes": len(payload),
        "md5": md5,
        "sha256": hashlib.sha256(payload).hexdigest(),
    }


def main() -> None:
    asset_records = []
    for asset in ASSETS:
        asset_id = asset["id"]
        api_url = (
            f"https://api.polyhaven.com/files/{quote(asset_id)}"
            f"?resolution={RESOLUTION}&format=gltf"
        )
        metadata = json.loads(read_url(api_url))
        package = metadata["gltf"][RESOLUTION]["gltf"]
        model_name = Path(unquote(urlparse(package["url"]).path)).name
        asset_root = ROOT / asset_id
        downloaded_files = [
            save_asset_file(
                package["url"], asset_root / model_name, package["md5"]
            )
        ]

        for relative_name, dependency in package.get("include", {}).items():
            relative_path = Path(unquote(relative_name))
            if relative_path.is_absolute() or ".." in relative_path.parts:
                raise RuntimeError(f"Unsafe dependency path: {relative_name}")
            downloaded_files.append(
                save_asset_file(
                    dependency["url"],
                    asset_root / relative_path,
                    dependency["md5"],
                )
            )

        asset_records.append(
            {
                "id": asset_id,
                "page": asset["page"],
                "author": asset["author"],
                "license": "CC0-1.0",
                "format": "glTF",
                "resolution": RESOLUTION,
                "model": f"{asset_id}/{model_name}",
                "files": downloaded_files,
            }
        )

    manifest = {
        "generated_on": date.today().isoformat(),
        "generator": "experiments/CompositionViewportRayTracing/third_party/PolyHaven/download_assets.py",
        "provenance": "Original 1K glTF files and referenced textures downloaded from Poly Haven's files API.",
        "assets": asset_records,
    }
    (ROOT / "asset_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
