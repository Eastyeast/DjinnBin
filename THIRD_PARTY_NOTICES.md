# Third-party acknowledgements

Djinn Bin's project-owned source is GPL-3.0-only; see LICENSE. This release
contains no bundled Python runtime, pip packages, Calibre, FFmpeg, AI model
weights, or other third-party executables. Third-party packages are obtained
separately through system package managers and pip and retain their original
copyright notices and licensing terms.
The project license does not replace those terms.

## Core dependencies

| Component | Purpose | Upstream licensing information |
|---|---|---|
| CPython (Python 3.12) | Interpreter, standard library | [Python Software Foundation and bundled-component licenses](https://docs.python.org/3.12/license.html) |
| Tcl/Tk | Tkinter GUI backend | [Tcl/Tk license](https://www.tcl-lang.com/about/support.html), [Tk license terms](https://github.com/tcltk/tk/blob/main/license.terms) |
| pip | Package installation | [pip license (MIT)](https://github.com/pypa/pip/blob/main/LICENSE.txt) |
| CustomTkinter (Tom Schimansky) | UI widgets and theme | [Upstream license](https://github.com/TomSchimansky/CustomTkinter/blob/master/LICENSE) |
| Pillow (PIL contributors) | Image processing | [Upstream license](https://github.com/python-pillow/Pillow/blob/main/LICENSE) |
| tkinterdnd2 (original wrapper by Michael Lange; packaged by community maintainers) | Drag and drop | [Wrapper source and public-domain notice](https://tkinterdnd.sourceforge.net/), [maintained package and TkDND information](https://github.com/Eliav2/tkinterdnd2) |
| darkdetect (Alberto Sottile) | System appearance detection via CustomTkinter | [BSD-3-Clause](https://github.com/albertosottile/darkdetect/blob/master/LICENSE) |
| packaging (PyPA contributors) | Package version handling via CustomTkinter | [Apache-2.0 OR BSD-2-Clause](https://github.com/pypa/packaging) |


Packages may include additional libraries, fonts and native components. Their
license files apply to the installed versions. Preserve those notices and check
their terms before redistributing any installed dependencies.

## Optional app software

Shared helper code references software that is not required to start Djinn Bin:
[FFmpeg](https://ffmpeg.org/legal.html), [rembg](https://github.com/danielgatis/rembg),
[ONNX Runtime](https://github.com/microsoft/onnxruntime), [OpenCV](https://opencv.org/license/),
[NumPy](https://numpy.org/doc/stable/license.html). Some apps also use [Calibre](https://calibre-ebook.com/about). Individual apps may need additional tools, models,
packages and services; their licenses and requirements belong with those apps.
Model weights may have different terms than the software used to run them.

Check applicable licenses before redistributing any downloaded software or model weights.
