"""Quick tests for filo misc and fileio helpers (no data folder needed)."""

import json

from filo import (
    batch_file_rename,
    data_to_line,
    line_to_data,
    list_all,
    list_files,
    load_csv,
    load_json,
    make_iterable,
    move_all,
    move_files,
    to_json,
)


def test_make_iterable():
    """Non-iterables become a 1-tuple; iterables (incl. strings) are unchanged."""
    assert make_iterable(5) == (5,)
    assert make_iterable("ab") == "ab"  # strings stay strings
    assert make_iterable([1, 2]) == [1, 2]
    assert make_iterable((1, 2)) == (1, 2)


def test_list_files_and_all(tmp_path):
    """list_files returns only files (optionally filtered by extension), sorted;
    list_all returns everything including folders, sorted."""
    (tmp_path / "b.txt").write_text("x")
    (tmp_path / "a.txt").write_text("x")
    (tmp_path / "c.png").write_text("x")
    (tmp_path / "sub").mkdir()
    assert [f.name for f in list_files(tmp_path)] == ["a.txt", "b.txt", "c.png"]
    assert [f.name for f in list_files(tmp_path, extension=".txt")] == [
        "a.txt",
        "b.txt",
    ]
    assert [p.name for p in list_all(tmp_path)] == ["a.txt", "b.txt", "c.png", "sub"]


def test_move_files_filters_by_extension(tmp_path):
    """move_files moves only files with the given extension; move_all moves all."""
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    dst.mkdir()
    (src / "a.txt").write_text("x")
    (src / "b.png").write_text("x")
    (src / "sub").mkdir()
    move_files(src=src, dst=dst, extension=".txt")
    assert (dst / "a.txt").exists() and not (src / "a.txt").exists()
    assert (src / "b.png").exists() and (src / "sub").exists()  # untouched
    move_all(src=src, dst=dst)
    assert (dst / "b.png").exists() and (dst / "sub").exists()
    assert not any(src.iterdir())


def test_batch_file_rename(tmp_path):
    """batch_file_rename renames files named `name` into `newname`, recursively."""
    (tmp_path / "old.txt").write_text("x")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "old.txt").write_text("x")
    (sub / "keep.txt").write_text("x")
    batch_file_rename("old.txt", "new.txt", path=tmp_path)
    assert (tmp_path / "new.txt").exists() and (sub / "new.txt").exists()
    assert not (tmp_path / "old.txt").exists() and not (sub / "old.txt").exists()
    assert (sub / "keep.txt").exists()


def test_line_data_roundtrip():
    """data_to_line / line_to_data are inverse (with dtype conversion)."""
    line = data_to_line([1, 2.5, 3], sep=",")
    assert line.endswith("\n")
    assert line_to_data(line, sep=",", dtype=float) == (1.0, 2.5, 3.0)


def test_csv_roundtrip(tmp_path):
    """load_csv reads a delimited file into a list of lists, skipping rows."""
    f = tmp_path / "data.csv"
    f.write_text("header1\theader2\n1\t2\n3\t4\n")
    data = load_csv(f, sep="\t", skiprows=1)
    assert data == [["1", "2"], ["3", "4"]]


def test_json_roundtrip(tmp_path):
    """to_json / load_json roundtrip a dict."""
    f = tmp_path / "data.json"
    payload = {"a": 1, "b": [1, 2, 3], "c": "x"}
    to_json(payload, f)
    assert load_json(f) == payload
    assert json.loads(f.read_text()) == payload
