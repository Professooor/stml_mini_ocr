#!/usr/bin/env bash
# Check a Document Automation (mini) installation on Oracle Linux 7.9. Prints PASS / FAIL per check.
#
#   bash deploy/oracle-linux-7.9/verify_installation.sh            (from /opt/mini_docauto)
#
# Read-only, except pytest, which writes only to a temporary folder.
set -uo pipefail

cd "$(dirname "$0")/../.." || exit 1
PY=.venv/bin/python
FAILED=0

check() {
    local name="$1"; shift
    if "$@"; then echo "[PASS] $name"; else echo "[FAIL] $name"; FAILED=$((FAILED + 1)); fi
}

echo "== System"
echo "   $(cat /etc/oracle-release 2>/dev/null || echo 'unknown OS') | $(ldd --version | head -1)"
check "system libraries for OpenCV (libGL, libSM, libICE, libXext)" \
    bash -c "ldconfig -p | grep -q libGL.so.1 && ldconfig -p | grep -q libSM.so.6 && ldconfig -p | grep -q libICE.so.6 && ldconfig -p | grep -q libXext.so.6"

echo "== Python and packages"
check "Python is 3.11.9" "$PY" -c "import platform, sys; sys.exit(platform.python_version() != '3.11.9')"
check "packages load (PyMuPDF, NumPy, ONNX Runtime, OpenCV, PaddleOCR, oracledb, FastAPI)" \
    "$PY" -c "import fitz, numpy, onnxruntime, cv2, paddleocr, oracledb, fastapi; print('   onnxruntime', onnxruntime.__version__, '| numpy', numpy.__version__, '| opencv', cv2.__version__)"
check "pip check" "$PY" -m pip check

echo "== Files"
check "OCR models" test -f models/PP-OCRv6_small_det_onnx/inference.onnx -a -f models/PP-OCRv6_small_rec_onnx/inference.onnx
check ".env exists" test -f .env
check "BUYER_TAX_NUMBERS is filled in .env" grep -Eq "^BUYER_TAX_NUMBERS=.+" .env
check "storage and logs are writable" bash -c "mkdir -p storage logs && test -w storage && test -w logs"

echo "== Oracle Instant Client (only needed for Thick mode)"
if ldconfig -p | grep -q libclntsh.so; then echo "[PASS] Instant Client found by ldconfig"; else echo "[INFO] no Instant Client in ldconfig: only Thin mode (ORACLE_CLIENT_LIB_DIR empty) will work"; fi

echo "== Tests"
if "$PY" -c "import pytest" 2>/dev/null; then
    check "pytest" "$PY" -m pytest -q
else
    echo "[SKIP] pytest not installed (pip install -r requirements-dev.txt -c constraints.txt)"
fi

echo "== Service"
if systemctl is-active --quiet mini-docauto; then
    PORT=$(grep -E '^APP_PORT=' .env | cut -d= -f2 | tr -d '\r')
    check "health endpoint" curl -sf -o /dev/null "http://127.0.0.1:${PORT:-8001}/api/health"
else
    echo "[SKIP] service mini-docauto is not running"
fi

echo
if [ "$FAILED" -eq 0 ]; then echo "All checks passed."; else echo "$FAILED check(s) failed."; fi
exit "$FAILED"
