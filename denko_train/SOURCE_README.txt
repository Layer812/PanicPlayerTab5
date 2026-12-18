Denko Train R34 / R35 — source layout
=====================================
Latest authoring scripts are kept in the EXACT original ZIP layout:
  r34/DENKO_R34_MASKED_CEL_FIX/tools/BUILD_R34.py
  r34/DENKO_R34_MASKED_CEL_FIX/assets/*.png  (not uploaded yet)
  r34/RUN_THIS_R34_MASKED_CEL_FIX.cmd
  r35/DENKO_R35_FIX_SCHEDULE_NATIVE/BUILD_R35.py
  r35/RUN_THIS_R35_SCHEDULE_FIX.cmd

R34 tool script uses parent.parent/assets, so retaining the tools/ and
assets/ directory relationship is essential. The code files now committed
were byte-checked against the original ZIP Git blob SHA.

Build prerequisites:
 - G:\panicCreationKit (or configurable equivalent) and its Python runtime
 - R24 converted FM files in F:\build\tmp\PAN_OUTPUT_R24
 - All R34 PNG assets in DENKO_R34_MASKED_CEL_FIX/assets

From F:\build\tmp (once all sources and assets are copied):
  RUN_THIS_R34_MASKED_CEL_FIX.cmd
  RUN_THIS_R35_SCHEDULE_FIX.cmd

To import archives into a Git clone (not automatically published):
  python denko_train/import_legacy_sources.py --archive-dir F:\build\tmp
  git add denko_train/source denko_train/SOURCE_IMPORT_MANIFEST.json
  git commit -m "source: import Denko Train authoring assets"
  git push origin main

No command above flashes Tab5 or changes existing PAN_OUTPUT_R24/R34.
Review provenance and media redistribution rights before committing.
