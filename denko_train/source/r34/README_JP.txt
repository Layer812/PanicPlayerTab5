Denko Train R34 — masked-CEL layer compositor
===================================================
Source is mirrored from the archived DenkoR34_MaskedLayers_FIX1.zip.
Output: F:\build\tmp\PAN_OUTPUT_R34\denkotrn.pan

Prerequisites:
- Python 3, Pillow, NumPy, panicCreationKit's tools/pt.py
- The adjacent assets/ folder, containing INTERIOR.png, 4 DENKO_*.png,
  15 SCENERY_*.png, 15 NEAR_POLE_*.png, 13 CROSSING_*.png.
- PAN_OUTPUT_R24: train.zmd / passing.zse / passingv.zmv (original FM).
- Windows default kit path G:\panicCreationKit.

Build from a sibling PAN_OUTPUT_R24 directory:
python denko_train/source/r34/BUILD_R34.py --root F:\build\tmp --kit G:\panicCreationKit --python G:\panicCreationKit\runtime\python\python.exe

R34 is NOT the approved final. It stopped in the browser after ~5.65 seconds;
R35 is a source patch on top of this version. The source assets are imported
separately with denko_train/import_legacy_sources.py.
