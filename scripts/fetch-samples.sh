#!/usr/bin/env bash
# Download the public sample images TANIK's tests use into ./samples/
# (gitignored) so you can try the offline matcher without your own data.
#
#   scripts/fetch-samples.sh            # into ./samples
#   SAMPLES_DIR=/tmp/s scripts/fetch-samples.sh
#
# Idempotent: files already present (non-empty) are skipped. Every download is
# time-boxed (curl --max-time). Needs: curl, python3 (stdlib only — used to
# transcode NIST's raw 8-bit .gray prints to PNG, which the matcher accepts).
#
# Sources (same as apps/inference/tests/conftest.py):
#   Iris        — Worldcoin open-iris demo images (public S3 bucket used by
#                 open-iris' colab/MatchingEntities.ipynb). Two captures of
#                 subject 1, one of subject 2. Check Worldcoin's open-iris
#                 repository for terms before redistributing.
#   Fingerprint — NIST MINEX III validation imagery (usnistgov/minex), a U.S.
#                 Government work, public domain in the United States.
#                 Distinct fingers only: there is no same-finger second
#                 impression in this set, so cross pairs show NO MATCH and a
#                 genuine-match demo needs your own second impression.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${SAMPLES_DIR:-$ROOT/samples}"
IRIS_DIR="$DEST/iris"
FP_DIR="$DEST/fingerprint"
RAW_DIR="$FP_DIR/.raw"

WLD_BASE="https://wld-ml-ai-data-public.s3.amazonaws.com/public-iris-images"
MINEX_BASE="https://raw.githubusercontent.com/usnistgov/minex/master/minexiii/validation/validation_imagery_raw"

for tool in curl python3; do
  command -v "$tool" >/dev/null 2>&1 || { echo "error: $tool not found" >&2; exit 1; }
done

mkdir -p "$IRIS_DIR" "$RAW_DIR"

fetch() { # url dest
  local url="$1" dest="$2"
  if [[ -s "$dest" ]]; then
    echo "  have  $(basename "$dest")"
    return
  fi
  curl -fsSL --max-time 60 --retry 2 -o "$dest.part" "$url"
  mv "$dest.part" "$dest"
  echo "  got   $(basename "$dest")"
}

echo "Iris — Worldcoin open-iris demo images"
fetch "$WLD_BASE/example_orb_image_1.png" "$IRIS_DIR/subject1_a.png"
fetch "$WLD_BASE/example_orb_image_2.png" "$IRIS_DIR/subject1_b.png"
fetch "$WLD_BASE/example_orb_image_3.png" "$IRIS_DIR/subject2_a.png"

echo "Fingerprint — NIST MINEX III validation imagery (public domain, US)"
# name:source:width:height — dimensions from minexiii_validation_data.h
FP_SPECS=(
  "a001_right_index:a001_02.gray:329:503"
  "a001_right_middle:a001_03.gray:332:533"
  "a002_right_index:a002_02.gray:341:519"
  "a002_left_index:a002_07.gray:355:535"
)
for spec in "${FP_SPECS[@]}"; do
  IFS=: read -r name src w h <<<"$spec"
  fetch "$MINEX_BASE/$src" "$RAW_DIR/$src"
  png="$FP_DIR/$name.png"
  if [[ -s "$png" ]]; then
    echo "  have  $name.png"
    continue
  fi
  python3 - "$RAW_DIR/$src" "$png" "$w" "$h" <<'PY'
import struct, sys, zlib
src, dst, w, h = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
raw = open(src, "rb").read()
if len(raw) != w * h:
    sys.exit(f"{src}: expected {w*h} bytes ({w}x{h}), got {len(raw)}")
rows = b"".join(b"\x00" + raw[y*w:(y+1)*w] for y in range(h))
def chunk(t, d):
    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
png = (b"\x89PNG\r\n\x1a\n"
       + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
       + chunk(b"IDAT", zlib.compress(rows, 9))
       + chunk(b"IEND", b""))
open(dst + ".part", "wb").write(png)
PY
  mv "$png.part" "$png"
  echo "  made  $name.png"
done

cat <<MSG

Samples in: $DEST
Try (from apps/inference, with the backend's Python env):
  python -m tanik_inference.cli match --modality iris $IRIS_DIR/subject1_a.png $IRIS_DIR/subject1_b.png   # same eye   -> MATCH
  python -m tanik_inference.cli match --modality iris $IRIS_DIR/subject1_a.png $IRIS_DIR/subject2_a.png   # other eye  -> NO MATCH
  python -m tanik_inference.cli match --modality fingerprint $FP_DIR/a001_right_index.png $FP_DIR/a002_right_index.png  # needs Java 17
MSG
