"""Create a dummy .h5 results file with the HDF5Results layout, without
using the filo classes (useful as a fixture / to test loading foreign files).

Usage: python make_dummy_h5.py [outfile]   (default: dummy_results.h5)
"""
import sys

import h5py
import numpy as np


def make_dummy_h5(filepath="dummy_results.h5"):
    with h5py.File(filepath, "w") as f:
        # root attrs: format identification
        f.attrs["format description"] = "dummy results"
        f.attrs["format version"] = "1.0"
        # data block
        data = f.create_group("data")
        sim = data.create_group("simulation")
        sim.create_dataset("times", data=np.array([0.0, 0.5, 1.0]))
        sim.create_dataset("front position", data=np.array([1e-3, 0.05, 0.2]))
        snaps = sim.create_group("snaps")
        snaps.create_dataset("times", data=np.array([0.0, 1.0]))
        snaps.create_dataset(
            "pressure field",
            data=np.stack([np.linspace(0.0, -1.0, 4), np.linspace(0.0, -2.0, 4)]),
        )
        data.create_group("analysis").create_dataset(
            "lw_tail fit", data=np.linspace(0.0, 1.0, 5) ** 2
        )
        # metadata block
        meta = f.create_group("metadata")
        meta.create_group("simulation").attrs["a_in"] = 0.97
        meta["simulation"].attrs["r0"] = ""          # "" encodes None
        meta.create_group("analysis").create_group("lw_tail").attrs["slope"] = 0.38
    print(f"dummy file written to {filepath}")
    return filepath


if __name__ == "__main__":
    make_dummy_h5(sys.argv[1] if len(sys.argv) > 1 else "dummy_results.h5")
