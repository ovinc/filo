"""Base class to manage analysis results and save/load data/metadata."""

from abc import ABC, abstractmethod
from pathlib import Path
import warnings

import numpy as np

try:
    import h5py

    _HAS_H5PY = True
except ImportError:
    h5py = None
    _HAS_H5PY = False


class ResultsBase(ABC):
    """Base class for classes that stores results and metadata to files.

    Can be used as is (without subclassing) but won't be able to
    interact with files.
    In order to interact (save/load) with files, define the following methods:
    - _load_data()
    - _save_data()
    - _load_metadata()
    - _save_metadata()
    OR if not using the default load and save methods defined below,
    use the custom names instead
    (see below)
    """

    # Optional but useful to identify format when loading old files
    format_description = None  # e.g. "Img analysis results"
    format_version = None  # e.g. "1.0"

    # define in subclass (e.g. 'Img_GreyLevel')
    # Note that the program will add extensions depending on context
    # (data or metadata).
    default_filename = "Results"

    # Define type of data (e.g. data / metadata and corresponding extensions)
    # Possible to change in subclasses.
    # Possible to put
    extensions = {
        "data": (".tsv",),
        "metadata": (".json",),
    }

    # What to add to the default filename or specified filename
    # needs to be same length as extensions above.
    # useful if two extensions are the same, to distinguish filenames
    filename_adds = {
        "data": ("",),
        "metadata": ("",),
    }

    # Corresponding loading and saving methods, possibility to put several
    # in order to save data to various files or different formats.
    # Must be same length as extensions above.
    load_methods = {
        "data": ("_load_data",),
        "metadata": ("_load_metadata",),
    }

    # idem for save methods
    save_methods = {
        "data": ("_save_data",),
        "metadata": ("_save_metadata",),
    }

    def __init__(self, savepath="."):
        """Init Results object

        Parameters
        ----------
        savepath : str or pathlib.Path object
            folder in which results are saved
        """
        self.reset()  # creates self.data and self.metadata
        self.savepath = Path(savepath)

    def __repr__(self):
        return (
            f"{type(self).__name__}(savepath={str(self.savepath)!r} "
            f"(format: '{self.format_description}', version '{self.format_version}'"
        )

    @classmethod
    def from_file(cls, filename, savepath="."):
        """Load a results object saved with save(filename)."""
        res = cls(savepath=savepath)
        res.load(filename)
        return res

    def _set_filename(self, filename):
        """Return default filename if filename is None, or filename input

        Parameters
        ----------
        filename : str
            File name without extension

        Returns
        -------
        str
            file name
        """
        return self.default_filename if filename is None else filename

    def _set_filepaths(self, filename, kind):
        """Return file depending on input filename and kind (data or metadata)

        Parameters
        ----------
        filename : str
            File name without extension

        Returns
        -------
        pathlib.Path
            file path
        """
        extensions = self.extensions[kind]
        filename_adds = self.filename_adds[kind]
        filenames = [
            self._set_filename(filename) + filename_add
            for filename_add in filename_adds
        ]
        return [
            self.savepath / (filename + extension)
            for filename, extension in zip(filenames, extensions)
        ]

    # How to initialize data and metadata attributes -------------------------

    def default_data(self):
        """Can be subclassed"""
        return None

    def default_metadata(self):
        """Can be subclassed"""
        return {}

    def reset(self):
        """Erase data and metadata from the results."""
        self.data = self.default_data()
        self.metadata = self.default_metadata()

    # ============= Global methods that load/save data/metadata ==============

    def save(self, filename=None):
        """Save analysis data and metadata into .tsv / .json files.

        Parameters
        ----------
        filename : str

            If filename is not specified, use default filenames.

            If filename is specified, it must be an str without the extension
            e.g. filename='Test' will create Test.tsv and Test.json files,
            containing tab-separated data file and metadata file, respectively.

        Returns
        -------
        None
        """
        self.savepath.mkdir(parents=True, exist_ok=True)
        self.save_data(data=self.data, filename=filename)
        self.save_metadata(metadata=self.metadata, filename=filename)

    def load(self, filename=None):
        """Load analysis data and metadata and stores it in self.data/metadata.

        Parameters
        ----------
        filename : str

            If filename is not specified, use default filenames.

            If filename is specified, it must be an str without the extension
            e.g. in the case of using json and csv/tsv,
            filename='Test' will create Test.tsv and Test.json files,
            containing tab-separated data file and metadata file, respectively.

        Returns
        -------
        None
            But stores data and metadata in self.data and self.metadata
        """
        self.data = self.load_data(filename=filename)
        self.metadata = self.load_metadata(filename=filename)

    # ==== More specific methods that load/save metadata and return them =====

    # ----------------- Common methods used by other methods -----------------

    def _load(self, kind, filename=None):
        """Method used for both load_data and load_metadata, see below)

        kind is 'data' or 'metadata'
        """
        loadmethods = self.load_methods[kind]
        filepaths = self._set_filepaths(filename, kind=kind)

        for filepath in filepaths:
            if not filepath.exists():
                raise FileNotFoundError(
                    f"{type(self).__name__}: no {kind} file at {filepath} "
                    f"(save first, or check filename/savepath)"
                )

        return [
            getattr(self, loadmethod)(filepath)
            for loadmethod, filepath in zip(loadmethods, filepaths)
        ]

    def _save(self, kind, data, filename=None):
        """Method used for both save_data and save_metadata, see below)

        kind is 'data' or 'metadata'
        """
        savemethods = self.save_methods[kind]
        filepaths = self._set_filepaths(filename, kind=kind)
        for savemethod, filepath in zip(savemethods, filepaths):
            getattr(self, savemethod)(data, filepath)

    # ------------------------------- Loading --------------------------------

    def load_data(self, filename=None):
        """Load analysis data from file and return it as pandas DataFrame.

        Parameters
        ----------
        filename : str

            If filename is not specified, use default filenames.

            If filename is specified, it must be an str without the extension,
            e.g. in the case of using json and csv/tsv,
            filename='Test' will load from Test.tsv.

        Returns
        -------
        Any
            Data in the form specified by user in _load_data()
            Typically a pandas dataframe.
        """
        loaded_data = self._load("data", filename=filename)
        return self.loaded_data_to_data(loaded_data)

    def load_metadata(self, filename=None):
        """Return analysis metadata from file as a dictionary.

        Parameters
        ----------
        filename : str

            If filename is not specified, use default filenames.

            If filename is specified, it must be an str without the extension, e.g.
            filename='Test' will load from Test.json.

        Returns
        -------
        dict
            Metadata in the form of a dictionary
        """
        loaded_metadata = self._load("metadata", filename=filename)
        return self.loaded_metadata_to_metadata(loaded_metadata)

    # -------------------------------- Saving --------------------------------

    def save_data(self, data, filename=None):
        """Save analysis data to file.

        Parameters
        ----------
        data : Any
            Data in the form specified by user in _load_data()
            Typically a pandas dataframe.

        filename : str

            If filename is not specified, use default filenames.

            If filename is specified, it must be an str without the extension,
            e.g. in the case of using json and csv/tsv,
            filename='Test' will save to Test.tsv.

        Returns
        -------
        None
        """
        return self._save("data", data=data, filename=filename)

    def save_metadata(self, metadata, filename=None):
        """Save analysis metadata (dict) to file.

        Parameters
        ----------
        metadata : dict
            Metadata as a dictionary

        filename : str

            If filename is not specified, use default filenames.

            If filename is specified, it must be an str without the extension, e.g.
            filename='Test' will load from Test.json.

        Returns
        -------
        None
        """
        return self._save("metadata", data=metadata, filename=filename)

    # ======== Default loading/saving behavior that can be subclassed ========

    def loaded_data_to_data(self, loaded_data):
        """How to go from the results of load_data into self.data

        Possibility to subclass, by default assumes just one
        data returned that goes directly into self.data
        """
        (data,) = loaded_data
        return data

    def loaded_metadata_to_metadata(self, loaded_metadata):
        """How to go from the results of load_metadata into self.metadata

        Possibility to subclass, by default assumes just one
        metadata returned that goes directly into self.metadata
        """
        (metadata,) = loaded_metadata
        return metadata

    # ------------------------------------------------------------------------
    # ===================== To be defined in subclasses ======================
    # ------------------------------------------------------------------------
    # NOTE: the names of the methods below must correspond to the ones
    # defined in the class attributes loadmethods / savedmethods.
    # If changed, this must be changed below as well

    def _load_data(self, filepath):
        """Return analysis data from file

        [Optional]

        Parameters
        ----------
        filepath : pathlib.Path object
            file to load the data from

        Returns
        -------
        Any
            Data in the form specified by user in _load_data()
            Typically a pandas dataframe.
        """
        pass

    def _save_data(self, data, filepath):
        """Write data to file

        [Optional]

        Parameters
        ----------
        data : Any
            Data in the form specified by user in _load_data()
            Typically a pandas dataframe.

        filepath : pathlib.Path object
            file to load the metadata from

        Returns
        -------
        None
        """
        pass

    def _load_metadata(self, filepath):
        """Return analysis metadata from file as a dictionary.

        [Optional]

        Parameters
        ----------
        filepath : pathlib.Path object
            file to load the metadata from

        Returns
        -------
        dict
            metadata
        """
        pass

    def _save_metadata(self, metadata, filepath):
        """Write metadata to file

        [Optional]

        Parameters
        ----------
        metadata : dict
            Metadata as a dictionary

        filepath : pathlib.Path object
            file to load the metadata from

        Returns
        -------
        None
        """
        pass


class SingleFileResultsBase(ResultsBase):
    """Single-file variant of ResultsBase: all kinds (data, metadata, ...)
    are stored in ONE file instead of one file per kind.

    Abstract: subclasses must set `extension` (e.g. ".h5") as a class
    attribute.  `filename_adds` and `extensions` are derived automatically in
    __init_subclass__, so every kind maps to the same path.
    """

    @property
    @abstractmethod
    def extension(self):
        """Extension of the single file, e.g. '.h5'.  Set as a class attribute
        in subclasses."""
        pass

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        kinds = list(cls.save_methods)
        cls.filename_adds = {kind: ("",) for kind in kinds}
        cls.extensions = {kind: (cls.extension,) for kind in kinds}


class HDF5Results(SingleFileResultsBase):
    """SingleFileResults with HDF5 serialization (one file per results object).

    File layout:
    attrs:      "format description", "format version"  (from format_description/format_version)
    data/       self.data     (dict -> group, list/ndarray -> dataset)
    metadata/   self.metadata (dict -> group, scalar -> attr, None -> "")

    Subclasses typically set default_filename, format_description, default_data(),
    default_metadata(); extension can be switched to ".hdf5" if necessary
    (default: ".h5")
    """

    extension = ".h5"  # override with ".hdf5" if preferred

    def __init__(self, savepath="."):
        if not _HAS_H5PY:
            raise ImportError(
                "HDF5Results requires h5py (pip install h5py, or filo[hdf5])"
            )
        super().__init__(savepath=savepath)

    # ------------------------------ hooks ----------------------------------
    def _save_data(self, data, filepath):
        with h5py.File(filepath, "a") as f:  # "a": the metadata hook appends
            self._write_node(f.require_group("data"), data)

    def _load_data(self, filepath):
        with h5py.File(filepath, "r") as f:
            return self._read_node(f["data"]) if "data" in f else {}

    def _save_metadata(self, metadata, filepath):
        with h5py.File(filepath, "a") as f:
            f.attrs["format description"] = (
                "" if self.format_description is None else self.format_description
            )
            f.attrs["format version"] = (
                "" if self.format_version is None else self.format_version
            )
            self._write_node(f.require_group("metadata"), metadata)

    def _load_metadata(self, filepath):
        with h5py.File(filepath, "r") as f:
            fd = f.attrs.get("format description", "")
            fv = f.attrs.get("format version", "")
            metadata = self._read_node(f["metadata"]) if "metadata" in f else {}

        # stringify file-side attrs (they read back as np.int64 / np.str_,
        # which would otherwise never match the class attributes)
        fd, fv = str(fd), str(fv)

        if self.format_description is not None and fd not in (
            "",
            str(self.format_description),
        ):
            warnings.warn(
                f"{type(self).__name__}: file format description {fd!r} != "
                f"class format_description {self.format_description!r}"
            )

        if self.format_version is not None and fv not in ("", str(self.format_version)):
            warnings.warn(
                f"{type(self).__name__}: file format version {fv!r} != "
                f"class format_version {self.format_version!r}"
            )

        return metadata

    # --------------------- recursive node write/read ------------------------
    @classmethod
    def _write_node(cls, group, obj):
        """Write obj (dict) into an h5py group: dict -> subgroup (recreated if
        it exists, so re-saving overwrites), list/tuple -> dataset (np.stack
        for a list of equal-shaped arrays, np.asarray otherwise), ndarray ->
        dataset as-is, scalar -> attribute (None stored as "")."""
        if not isinstance(obj, dict):
            raise TypeError(f"_write_node expects a dict, got {type(obj)}")
        for k, v in obj.items():
            if k in group:
                del group[k]
            if isinstance(v, dict):
                cls._write_node(group.create_group(k), v)
            elif isinstance(v, (list, tuple)):
                if len(v) > 0 and isinstance(v[0], np.ndarray):
                    arr = np.stack(v)      # list of fields -> one matrix
                else:
                    arr = np.asarray(v)    # list of scalars -> 1D dataset
                group.create_dataset(k, data=arr)
            elif isinstance(v, np.ndarray):
                group.create_dataset(k, data=v)   # already an array: store as-is
            else:
                group.attrs[k] = "" if v is None else v

    @classmethod
    def _read_node(cls, node):
        """Inverse of _write_node: dataset -> array, group -> dict (attrs +
        children)."""
        if isinstance(node, h5py.Dataset):
            return node[:]
        out = {k: node.attrs[k] for k in node.attrs}
        for k in node:
            out[k] = cls._read_node(node[k])
        return out
