"""Stream members into a sibling temporary ZIP and verify before publication."""

import hashlib
import os
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = "Recovery"
_CHUNK = 1024 * 1024


def _write(archive: ZipFile, name: str, source: Path | bytes) -> str:
    if isinstance(source, bytes):
        archive.writestr(name, source)
        return hashlib.sha256(source).hexdigest()
    digest = hashlib.sha256()
    with source.open("rb") as stream, archive.open(name, "w", force_zip64=True) as dest:
        while chunk := stream.read(_CHUNK):
            digest.update(chunk)
            dest.write(chunk)
    return digest.hexdigest()


def publish(files: dict[str, Path | bytes], target: Path) -> None:
    if target.suffix.lower() != ".zip" or target.is_symlink():
        raise ValueError("Choose a regular .zip output")
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "release.zip"
        hashes = []
        with ZipFile(stage, "w", compression=ZIP_DEFLATED) as archive:
            for name, source in sorted(files.items()):
                key = PurePosixPath(name)
                if key.is_absolute() or ".." in key.parts or "\\" in name or str(key) != name:
                    raise ValueError(f"Unsafe release path {name}")
                if isinstance(source, Path) and source.resolve() == target.resolve():
                    raise ValueError("Output would overwrite an input")
                archive.compression = (
                    ZIP_STORED if key.suffix in {".png", ".pdf", ".zip", ".jpg"} else ZIP_DEFLATED
                )
                digest = _write(archive, f"{ROOT}/{name}", source)
                hashes.append(f"{digest}  {name}\n")
            archive.writestr(f"{ROOT}/SHA256SUMS", "".join(hashes))
        with ZipFile(stage) as check:
            if bad := check.testzip():
                raise ValueError(f"Corrupt release member {bad}")
        os.replace(stage, target)
