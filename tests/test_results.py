"""Tests for filo.results: ResultsBase, SingleFileResultsBase, HDF5Results."""
import shutil
from pathlib import Path

import h5py
import numpy as np
import pytest

from filo.results import HDF5Results, SingleFileResultsBase

# Paths to the test data (relative to this file: tests/ -> repo root -> data/hdf5)
DATA_PATH = Path(__file__).parent.parent / "data" / "hdf5"      # ../data/hdf5
DUMMY_FILENAME = "dummy_results"                                # tracked dummy file
UNTRACKED_PATH = DATA_PATH / "untracked"                        # gitignored writes


@pytest.fixture(autouse=True)
def _untracked_dir():
    """Create the untracked folder before each test, remove it after."""
    UNTRACKED_PATH.mkdir(parents=True, exist_ok=True)
    yield UNTRACKED_PATH
    shutil.rmtree(UNTRACKED_PATH, ignore_errors=True)


class DummyHDF5(HDF5Results):
    """Minimal concrete HDF5Results subclass used by the tests."""

    default_filename = "dummy"
    format_description = "dummy results"
    format_version = "1.0"

    def default_data(self):
        return {
            "simulation": {"times": [], "snaps": {"pressure field": []}},
            "analysis": {},
        }

    def default_metadata(self):
        return {"simulation": {"a_in": 0.97, "r0": None}, "analysis": {}}


def _filled(res):
    """Fill a DummyHDF5 with a small but representative data/metadata set."""
    res.data["simulation"]["times"] = [0.0, 0.5, 1.0]
    res.data["simulation"]["snaps"]["pressure field"] = [
        np.linspace(0.0, -1.0, 4),
        np.linspace(0.0, -2.0, 4),
    ]
    res.data["analysis"]["lw_tail fit"] = np.linspace(0.0, 1.0, 5) ** 2
    res.metadata["analysis"]["lw_tail"] = {"slope": 0.38}
    return res


def test_single_file_and_roundtrip():
    """save() writes ONE .h5 file (no separate data/metadata files) with
    root format attrs and data/ + metadata/ groups; from_file() reads
    everything back (lists of arrays come back as 2D matrices)."""
    res = _filled(DummyHDF5(savepath=UNTRACKED_PATH))
    res.save("run")
    assert [f.name for f in UNTRACKED_PATH.iterdir()] == ["run.h5"]  # single file
    with h5py.File(UNTRACKED_PATH / "run.h5") as f:
        assert set(f.keys()) == {"data", "metadata"}
        assert f.attrs["format description"] == "dummy results"
        assert str(f.attrs["format version"]) == "1.0"
    res2 = DummyHDF5.from_file("run", savepath=UNTRACKED_PATH)
    assert res2.data["simulation"]["times"].tolist() == [0.0, 0.5, 1.0]
    assert res2.data["simulation"]["snaps"]["pressure field"].shape == (2, 4)
    assert res2.data["analysis"]["lw_tail fit"].shape == (5,)
    assert res2.metadata["simulation"]["r0"] == ""                   # None -> ""
    assert float(res2.metadata["analysis"]["lw_tail"]["slope"]) == 0.38


def test_none_format_attrs_do_not_crash():
    """format_description/format_version = None must not crash the HDF5
    writer (h5py rejects None attrs): they are stored as "" and loading
    does not warn because None means 'don't care'."""
    class NoFormat(HDF5Results):
        default_filename = "nf"
        format_description = None
        format_version = None

        def default_data(self):
            return {"x": [1.0]}

        def default_metadata(self):
            return {}

    res = NoFormat(savepath=UNTRACKED_PATH)
    res.save()                       # must not raise despite None attrs
    with h5py.File(UNTRACKED_PATH / "nf.h5") as f:
        assert f.attrs["format description"] == ""
        assert f.attrs["format version"] == ""
    res2 = NoFormat.from_file("nf", savepath=UNTRACKED_PATH)   # no warning expected
    assert res2.data["x"].tolist() == [1.0]


def test_format_mismatch_warns():
    """Loading a file whose format version differs from the class attribute
    emits a warning (but still loads)."""
    res = _filled(DummyHDF5(savepath=UNTRACKED_PATH))
    res.save("run")
    with h5py.File(UNTRACKED_PATH / "run.h5", "a") as f:
        f.attrs["format version"] = "9.9"
    with pytest.warns(UserWarning, match="format version"):
        DummyHDF5.from_file("run", savepath=UNTRACKED_PATH)


def test_resave_overwrites():
    """Saving again over the same file replaces the written entries instead
    of raising (delete-and-recreate per key in append mode)."""
    res = _filled(DummyHDF5(savepath=UNTRACKED_PATH))
    res.save("run")
    res.data["simulation"]["times"] = [0.0, 1.0]
    res.save("run")                                       # must not raise
    res2 = DummyHDF5.from_file("run", savepath=UNTRACKED_PATH)
    assert res2.data["simulation"]["times"].tolist() == [0.0, 1.0]


def test_load_missing_file_raises():
    """Loading a non-existent results file raises a clear FileNotFoundError
    naming the missing path and kind."""
    res = DummyHDF5(savepath=UNTRACKED_PATH)
    with pytest.raises(FileNotFoundError, match="no data file"):
        res.load("does_not_exist")


def test_single_file_base_is_abstract():
    """SingleFileResultsBase cannot be instantiated directly: the abstract
    `extension` is enforced through the ABCMeta metaclass inherited from
    ResultsBase(ABC)."""
    with pytest.raises(TypeError):
        SingleFileResultsBase()


def test_extension_switch():
    """A subclass can switch the single file's extension via the `extension`
    class attribute; `extensions` is derived automatically by
    __init_subclass__, so save/load use the new extension."""
    class Hdf5(DummyHDF5):
        extension = ".hdf5"

    assert DummyHDF5.extensions == {"data": (".h5",), "metadata": (".h5",)}
    assert Hdf5.extensions == {"data": (".hdf5",), "metadata": (".hdf5",)}
    res = _filled(Hdf5(savepath=UNTRACKED_PATH))
    res.save("run")
    assert (UNTRACKED_PATH / "run.hdf5").exists()
    assert not (UNTRACKED_PATH / "run.h5").exists()
    loaded = Hdf5.from_file("run", savepath=UNTRACKED_PATH)
    assert loaded.data["simulation"]["times"].tolist() == [0.0, 0.5, 1.0]


def test_write_node_rejects_non_dict():
    """_write_node only accepts dicts at the top level (a list would be
    ambiguous between dataset and group)."""
    res = DummyHDF5(savepath=UNTRACKED_PATH)
    with h5py.File(UNTRACKED_PATH / "x.h5", "w") as f:
        with pytest.raises(TypeError):
            res._write_node(f, [1, 2, 3])


def test_load_tracked_dummy_file():
    """The tracked dummy_results.h5 (in data/hdf5/, written by make_dummy_h5.py
    with raw h5py) loads fine: the on-disk layout (root attrs, data/,
    metadata/) is all that matters, not who wrote the file."""
    res = DummyHDF5.from_file(DUMMY_FILENAME, savepath=DATA_PATH)
    assert res.data["simulation"]["times"].tolist() == [0.0, 0.5, 1.0]
    assert res.data["simulation"]["snaps"]["pressure field"].shape == (2, 4)
    assert float(res.metadata["simulation"]["a_in"]) == 0.97
    assert float(res.metadata["analysis"]["lw_tail"]["slope"]) == 0.38
