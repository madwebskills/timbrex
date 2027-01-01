# Building TimbreX

Use 64-bit Python 3.11 with Tk on Windows 11. In a virtual environment run `python -m pip install -r requirements-live.txt pyinstaller==6.16.0`.

The [decoder tables](../data/README.md) are included. The portable build needs one additional local input.

- `captures/cable46.zip` is the original standard VB-CABLE Pack 46 archive from [VB-Audio](https://vb-audio.com/Cable/). The installer checks the archive against the digest in `src/timbrex_setup.py`.

With that archive in place, run `python -m PyInstaller TimbreX.spec` from the project root. The result is `dist/TimbreX.exe`.

Run `python scripts/check_split.py` and `python scripts/check_playback_restore.py` to check stereo routing and speaker recovery without a receiver.
