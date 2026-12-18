Source mirror and import
========================
This folder tracks the creative Denko Train .PAN project. The original player
firmware lives in overlays/ plus pinned X68KTab5 submodule.

The latest R35 script is mirrored verbatim at source/r35/BUILD_R35.py.
Its original R35 ZIP wrapper assumes a sibling PAN_OUTPUT_R34 folder. Do not
mistake this delta for a standalone complete R35 build.

To restore the missing legacy source/assets from Windows archives into a clone:
  python denko_train/import_legacy_sources.py --archive-dir F:\build\tmp

The importer checks paths and preserves identical existing files; it refuses
to overwrite modified bytes. Review media rights and the generated
denko_train/SOURCE_IMPORT_MANIFEST.json before ordinary git add/commit/push.
This step does NOT occur just because the importer source is committed.
No force push, no flash and no input file mutation.

For a correct end-to-end reproduction also recover the complete R24 FM binaries
from PAN_OUTPUT_R24 and compare the newly generated R35 PAN SHA with the user's
verified R35 binary. These files are not included by the importer unless
present in its named ZIP inputs. See SOURCE_STATUS.txt and TODO.txt.
