"""Exercise the dewarper process contract with synthetic pixels and coordinate maps."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from book_ocr.recovery.evaluation.survey.envs import FREEZE_NAME, env_dir
from book_ocr.recovery.preprocess.constants import (
    DEWARP_AUTO,
    DEWARP_OPENCV,
    DEWARP_PAGE,
    DEWARP_UVDOC,
)
from book_ocr.recovery.preprocess.dewarp import external, warp
from book_ocr.recovery.preprocess.dewarp.tooling import page_dewarp_version, uvdoc_version
from book_ocr.recovery.preprocess.images import read_grey, write_png
from book_ocr.recovery.preprocess.variants.photometric import (
    denoise,
    flatten_background,
    lift_gutter,
    local_contrast,
)


@pytest.mark.parametrize(
    ("mode", "reason"),
    [
        ("timeout", "timed out"),
        ("exit", "synthetic failure"),
        ("no-image", "wrote no image"),
        ("no-maps", "no point map"),
        ("bad-maps", "point map does not match"),
        ("ok", None),
    ],
)
def test_dewarper_returns_the_map_or_specific_reason(tmp_path, monkeypatch, mode, reason) -> None:
    env = env_dir(tmp_path, "light")
    python = env / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.touch()
    source = np.full((12, 18), 180, dtype=np.uint8)
    y, x = np.indices(source.shape, dtype=np.float32)

    def run(argv, **kwargs):
        assert argv[:2] == [str(python), "-I"] and Path(argv[2]).is_file()
        assert np.array_equal(read_grey(Path(argv[3])), source)
        assert kwargs["env"]["PATH"].startswith(str(python.parent))
        if mode == "timeout":
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        if mode == "exit":
            kwargs["stdout"].write("synthetic failure")
            return SimpleNamespace(returncode=1)
        out = Path(argv[4])
        if mode != "no-image":
            write_png(out / external.VARIANT_IMAGE, source)
        if mode != "no-maps":
            np.savez(out / "maps.npz", map_x=x if mode != "bad-maps" else x[:-1], map_y=y)
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(external.subprocess, "run", run)
    if reason:
        result = external.run_page_dewarp(source, tmp_path)
        assert isinstance(result, str) and reason in result
    else:
        params = {}
        result = warp.resolve_warp(source, DEWARP_AUTO, tmp_path, params)
        assert isinstance(result, external.Warp) and np.array_equal(result.map_x, x)
        assert params == {"method": DEWARP_PAGE}


def test_external_diagnostics_and_auto_fallback(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    source = np.full((12, 18), 180, dtype=np.uint8)
    paddle = env_dir(tmp_path, "paddle")
    assert uvdoc_version() is None
    interpreter = paddle / "bin" / "python"
    interpreter.parent.mkdir(parents=True)
    interpreter.touch()
    assert uvdoc_version() == "installed"
    freeze = paddle / FREEZE_NAME
    freeze.write_text("Other==2\nPaddleOCR==3.7.0\n")
    assert uvdoc_version() == "3.7.0"
    freeze.write_text("Other==2\n")
    assert uvdoc_version() == "installed"
    assert page_dewarp_version(tmp_path) is None
    params = {}
    fallback = warp.resolve_warp(source, DEWARP_AUTO, tmp_path, params)
    assert isinstance(fallback, external.Warp)
    assert params == {
        "method": DEWARP_OPENCV,
        "fallback_from": DEWARP_PAGE,
        "fallback_reason": "light environment is not installed",
    }
    assert warp.resolve_warp(source, DEWARP_PAGE, tmp_path, {}) == params["fallback_reason"]
    assert "unknown" in warp.resolve_warp(source, "made-up", tmp_path, {})
    result = warp.resolve_warp(source, DEWARP_UVDOC, tmp_path / "missing", {})
    assert result == "paddle environment is not installed"


@pytest.mark.parametrize("side", ["top", "right", "bottom", "left"])
def test_edge_lift_preserves_the_centre_and_pixel_grid(side) -> None:
    page = np.full((48, 64), 225, dtype=np.uint8)
    edge = {
        "left": np.s_[:, :4],
        "right": np.s_[:, -4:],
        "top": np.s_[:4, :],
        "bottom": np.s_[-4:, :],
    }[side]
    page[edge] = 80
    lifted = lift_gutter(page, side, 4)
    assert np.all(lifted[edge] > page[edge])
    assert np.array_equal(lifted[4:-4, 4:-4], page[4:-4, 4:-4])
    assert lift_gutter(page, "none", 4) is page
    for recipe in (flatten_background, local_contrast, denoise):
        result = recipe(page)
        assert result.shape == page.shape and result.dtype == page.dtype
