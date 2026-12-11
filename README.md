About
=====

**filo** is a Python 3 package for **file management and analysis of file series**. Its main purpose is to provide a `FileSeries` class to manage series of files (e.g. series of images or series of spectra from time-lapse experiments), possibly spread out across multiple folders, using a custom `File` class. In particular, file creation time is detected automatically and can be accessed as a *pandas* dataframe.

On top of that, the package provides:

- **Results storage**: a `ResultsBase` base class to store analysis results and metadata and save/load them into/from files (with a ready-made single-file HDF5 backend, `HDF5Results`, and `SingleFileResultsBase` for other single-file formats;
- **Data series and analysis framework**: `DataSeries` (raw data + metadata of a file series), `AnalysisBase` (base class to define analyses on data series), with supporting modules for reading raw files (`readers`), interactive viewing (`viewers`), analysis parameters (`parameters`), output formatting (`formatters`), and parallel processing (`multiprocess`);
- **Utilities**: resampling of dataframes, csv/json file io, and misc file handling functions (list, move, rename files, ...).

See summary of functions and classes below, and associated docstrings for details.
The notebooks `ExampleDataSeries.ipynb`, `ExampleFileSeries.ipynb` and `ExampleResample.ipynb` also provide interactive examples.

Install
=======

```bash
pip install filo
pip install filo[hdf5]  # in case HDF5Results is used
```

Contents
========

- [`FileSeries` class](#fileseries-class): manage series of files (images, spectra, ...) potentially spread over multiple folders, with automatic creation-time tracking (`File` objects, `info` DataFrame)

- [Results classes](#results-classes): store experimental, simulation, or analysis data (+ metadata) and save/load them
  - `ResultsBase`: generic base class (custom file formats) for saving metadata and data to different files
  - `SingleFileResultsBase` / `HDF5Results`: subclasses to save to a single file backends (e.g., HDF5)

- [Data and data analysis](#data-and-data-analysis): `DataSeries`, `AnalysisBase`, ...

- [Other modules](#other-modules): viewers, readers, parameters, formatters, multiprocess, json/csv I/O

- [Resampling](#resampling): `create_bins_centered_on()`, `resample_dataframe()`

- [Misc. functions](#misc-functions): list/move/rename files, csv line formatting, `make_iterable`

- [Tests](#tests)

- [Requirements](#requirements), [Author](#author), [License](#license)



`FileSeries` class
==================

Class to manage series of files of the same type (e.g. image series or spectra series from time-lapse experiments), possibly spread out across multiple folders. The main purpose of the class is to be subclassed in other modules specialized for analysis of specific experiment types, but it can be used as is, i.e. to extract timing info of series of files.

The main idea is that files are attributed a unique identifier (`num`) that starts at 0 in the first folder. Each file is described by an object of the `File` class that stores file path, identifier, and a time attribute.

**Note**: the time attribute is automatically extracted as the creation/modification time of the file (*st_mtime*), but can be overwritten with external information, or can be defined differently by subclassing the `get_unix_time()` method.

The file objects are accessed by indexing the series directly: `series[i]` is the `filo.File` object with identifier `num=i`. The correspondence between identifier, actual files, and file times is summarized in the `FileSeries.info` attribute, which is a pandas DataFrame tied to the file list, and which can be saved into a csv file. Loading options also exist to update file data using data stored in external files.


### `FileSeries` Methods / constructors
- `FileSeries.auto(folders, extension, refpath)`: classmethod; create a series by automatic detection of files in one or several folders,
- `FileSeries.from_list(filelist, refpath)`: classmethod; create a series from a list of `File` objects,
- `FileSeries.from_csv(filepath, sep, refpath)`: classmethod; create a series from a csv file,
- `to_csv(filepath, sep)`: save info of files into csv file,
- `update_times(filepath, sep)`: keep current file info but only update time from info in csv file.

### `FileSeries` Attributes and properties

#### Regular attributes
- `folders`: list of folders (`pathlib.Path` objects) across which the file series is spread,
- `refpath`: reference path from which folders are expressed (e.g. in the `info` DataFrame),
- files are accessed by indexing the series directly: `series[num]` is the `File` object with identifier `num`;
  `len(series)` is the number of files, and `for file in series` iterates over all `File` objects.

#### Read-only properties
(derived from regular attributes and methods)
- `info`: pandas DataFrame containing info (number, folder, filename, time) of files; re-calculated every time `self.info` is called and thus reflects changes in the file list.
- `duration`: datetime.Timedelta object, time difference between last file and first file in the series

The series is also directly sized and iterable: `len(series)` returns the
number of files (`__len__`), and `for file in series:` iterates over the `File`
objects (`__iter__`).


### `File` objects

`File` objects in the series have the following attributes:
- `path`: Pathlib object of the file,
- `num`: identifier of file within (int). In the series context, `num` starts at 0 in the first folder,
- `time`: unix time (float, in seconds), automatically extracted from the file modification time
  (can be changed later if needed).

with the following additional read-only properties derived from the ones above for convenience
- `folder` Pathlib object of the parent directory containing the file,
- `name`: filename (str).


### Examples

(See **ExampleFileSeries.ipynb** for examples with actual data).

```python
from filo import FileSeries

# create series object of .png files located in 2 folders img1 and img2 ------
series = FileSeries.auto(folders=['img1', 'img2'], extension='.png', refpath='analysis')

# Access individual files in the file series ---------------------------------
series[0]        # first file in the first folder
series[3].path   # actual pathlib object
series[55].num   # should always be equal to 55
series[10].time  # unix time of file creation
len(series)      # number of files in the series

# Manage the infos DataFrame -------------------------------------------------
series.info            # see all file info in form of a pandas DataFrame
series.to_csv('FileSeries_Info.tsv')  # save info into a csv/tsv file (filename can be specified)

# Update series objects and series.info --------------------------------------
series = FileSeries.from_csv('Other_File_Info.tsv', refpath='analysis')  # rebuild series from external file
series.update_times('Other_File_Info.tsv')   # update time information but keep other info
series.to_csv('FileSeries_Info_New.tsv')  # save updated info into new file
```

**Note**: `extension` is optional, to consider only files with a certain extension, e.g. `'.txt'`. If left blank, all files considered (excluding directories).



Results classes
===============

`ResultsBase`
-------------

`ResultsBase` is a base class for objects that **store analysis results** (the `data` attribute, any Python object) **together with metadata** (the `metadata` attribute, a dict) and know how to **save/load them to/from files**.

The file handling is generic and driven by class attributes:
- `extensions` and `filename_adds`: for each *kind* (`'data'`, `'metadata'`), which file extension(s) and filename additions to use -  this allows e.g. one `.tsv` + one `.json` file (the defaults), or a single shared file (see `SingleFileResultsBase` below);
- `load_methods` / `save_methods`: which methods to call for each kind.

To make a results class file-compatible, subclass it and redefine the four hooks (the `filepath` is computed for you from the attributes above):

- `_save_data(self, data, filepath)`: write `self.data`-shaped object to file
- `_load_data(self, filepath)`: read it back
- `_save_metadata(self, metadata, filepath)`: write metadata dict to file
- `_load_metadata(self, filepath)`: read it back

Minimal example (data as `.npy`, metadata as `.json`):

```python
import json
import numpy as np
from filo import ResultsBase

class ArrayResults(ResultsBase):
    default_filename = "results"
    extensions = {"data": (".npy",), "metadata": (".json",)}
    filename_adds = {"data": ("_data",), "metadata": ("_meta",)}

    def default_data(self):
        return {"x": np.array([])}

    def default_metadata(self):
        return {"comment": ""}

    def _save_data(self, data, filepath):
        np.save(filepath, data["x"])

    def _load_data(self, filepath):
        return {"x": np.load(filepath)}

    def _save_metadata(self, metadata, filepath):
        with open(filepath, "w") as f:
            json.dump(metadata, f)

    def _load_metadata(self, filepath):
        with open(filepath) as f:
            return json.load(f)

res = ArrayResults(savepath=".")
res.data["x"] = np.linspace(0, 1, 5)
res.metadata["comment"] = "demo"
res.save("run")                              # writes run_data.npy + run_meta.json
res2 = ArrayResults.from_file("run", savepath=".")
res2.data["x"]                            # array([0. , 0.25, 0.5 , 0.75, 1. ])
```

Then it provides the following methods and attributes:

### Methods

- `save()`: save analysis data and metadata
- `load()`: load analysis data and metadata from files (stores them in the `data` and `metadata` attributes; see below)
- `from_file()`: classmethod; load a saved results object in one call
- `load_data()`: load and return data loaded from file
- `load_metadata()`: load and return dictionary of metadata loaded from file
- `save_data()`: save only data
- `save_metadata()`: save only metadata
- `reset()`: reset `data` and `metadata` to their defaults (`default_data()` / `default_metadata()`)

### Attributes
- `data`, analysis data
- `metadata`, analysis metadata
- `format_description`, `format_version`: optional class attributes identifying the file format (e.g. written as root attributes of HDF5 files, checked with a warning on load)


`HDF5Results` (and `SingleFileResultsBase`)
-------------------------------------------

`SingleFileResultsBase` is a `ResultsBase` variant that stores all kinds (data, metadata) in one single file instead of one file per kind. It is abstract: subclasses must set the `extension` class attribute (e.g. `'.h5'`, or `'.hdf5'`); `extensions`/`filename_adds` are then derived automatically.

`HDF5Results` (requires `pip install filo[hdf5]`) is a ready-to-use HDF5 backend:

```python
from filo import HDF5Results

class MyResults(HDF5Results):
    default_filename = "run"
    format_description = "my results"
    format_version = "1.0"
    # extension = ".hdf5"   # optional, default ".h5"

    def default_data(self):
        return {"simulation": {"times": []}, "analysis": {}}

    def default_metadata(self):
        return {"simulation": {}, "analysis": {}}

res = MyResults(savepath=".")
res.data["simulation"]["times"] = [0.0, 0.5, 1.0]
res.save("run")                            # writes run.h5 (single file)
res2 = MyResults.from_file("run", savepath=".")
```

File layout of the .h5 file: root attributes "format description" / "format version", a data/ group (dict -> group, list/ndarray -> dataset) and a metadata/ group (dict -> group, scalar -> attribute, None stored as ""). Files are opened in append mode, so re-saving the same filename overwrites the written entries in place while other entries are kept.



Data and data analysis
======================

`DataSeries` (in *data_series.py*) manages a series of raw data plus metadata, with corrections/transforms applied on read:

- constructor: `DataSeries(savepath='.', corrections=(), transforms=(), reader=None, viewer=None)`
- `read(num=0, correction=True, transform=True)`, `show()`, `inspect()`, `animate(start, end, skip, ...)`
- properties `nums`, `ntot`, `active_transforms`, `active_corrections`; methods `save_transforms()` / `load_transforms()`, `reset_transforms()` / `reset_corrections()`, `cache_info()` / `clear_cache()`

`AnalysisBase` (in *analysis.py*) runs an analysis over a `DataSeries`: `run(start=0, end=None, skip=1, parallel=False, nprocess=None)`, plus `show()` / `inspect()` of the results; subclasses define `analyze(num, details=False)`. `FormattedAnalysisBase` additionally formats and stores results via a `Results` object.

(see e.g. *ExampleDataSeries.ipynb*)


Resampling
==========

Functions:
- `create_bins_centered_on()`
- `resample_dataframe()`

(see *ExampleResample.ipynb*)

Other modules
=============

- *viewers.py*: `DataViewerBase`, `AnalysisViewerBase`, `FormattedAnalysisViewerBase`, `KeyPressSlider`: base classes and interactive matplotlib tools for inspection of data series and analysis results.

- *readers.py*: `DataSeriesReaderBase`:  base class to read raw experiment files into a `DataSeries`.

- *parameters.py*: `ParameterBase`, `TransformParameterBase`, `CorrectionParameterBase`:  base classes for parameters applied to file/image series and analysis.

- *formatters.py*: `FormatterBase`, `PandasFormatterBase`:  base classes to format analysis output (e.g., text / pandas).

- *multiprocess.py*: `Multiprocess`: convenience tool to run analysis on file series in parallel.

- *fileio.py*: `load_json()`, `to_json()` -  json load/dump helpers (alongside `load_csv`, `data_to_line`, `line_to_data`).


Misc. Functions
===============

```python
# List files and folders -----------------------------------------------------
list_files(path='.', extension='')  # all files in a folder, sorted by name
list_all(path='.')  # all contents of a folder, sorted by name

# Move files and folders -----------------------------------------------------
move_files(src='.', dst='.', extension='')  # move only files with some suffix
move_all(src='.', dst='.')  # move everything

# Line formatting for csv ----------------------------------------------------
load_csv(file, sep='\t', skiprows=2)  # load csv into list of lists
data_to_line(data, sep='\t')  # iterable data to a line with \n, separated with separator sep.
line_to_data(line, sep='\t', dtype=float) # "Inverse of data_to_line(). Returns data as a tuple of type dtype.

# Misc -----------------------------------------------------------------------
batch_file_rename(name, newname, path='.')  # rename recursively files named name into newname
make_iterable(x):  # Transform non-iterables into a tuple, but keeps iterables unchanged
```


Tests
=====

```bash
pip install filo[test]
python -m pytest
```


Requirements
============

- python >= 3.8

Dependencies:
- pandas (for managing data in `FileSeries` class)
- matplotlib (for interactive inspection of series data)

Optional:
- h5py (for the `HDF5Results` backend; `pip install filo[hdf5]`)

Author
======
Olivier Vincent
(ovinc.py@gmail.com)

License
=======

3-clause BSD (see *LICENSE* file)
