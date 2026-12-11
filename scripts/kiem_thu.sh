#!/usr/bin/env sh
# Chạy toàn bộ kiểm thử của ViGuard bằng một lệnh. Dùng chung cho: chạy tay, git pre-commit,
# Claude Code (gọi sau khi sửa code) và GitHub Actions, nên kết quả ở mọi nơi giống nhau.
#
#   sh scripts/kiem_thu.sh
#   TEST_DATABASE_URL=postgresql://... sh scripts/kiem_thu.sh     # chạy thêm test PostgreSQL
#   VIGUARD_GLINER_PATH=... sh scripts/kiem_thu.sh                 # chạy thêm test mô hình thật
#
# Python: biến VIGUARD_PYTHON, nếu không có thì .venv của repo, cuối cùng là python trong PATH.
# Cài thêm eval/requirements-test.txt cùng constraints.txt để test bảng/biểu đồ.
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
if [ -n "$VIGUARD_PYTHON" ]; then PY=$VIGUARD_PYTHON
elif [ -x "$ROOT/.venv/Scripts/python.exe" ]; then PY="$ROOT/.venv/Scripts/python.exe"
elif [ -x "$ROOT/.venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"
else PY=python
fi
export PYTHONIOENCODING=utf-8

echo "== Engine"
(cd "$ROOT/engine" && "$PY" -m pytest -q -p no:cacheprovider)
echo "== Eval (chỉ số, bộ dữ liệu)"
(cd "$ROOT/eval" && "$PY" -m pytest -q -p no:cacheprovider test_metrics.py test_benchmark.py test_benchmark_drive.py test_real_input_loader.py test_notebook_worker.py test_comment_sang_nhan.py test_kiem_dinh_b.py test_pdf_sang_nhan.py test_notebook_kiem_dinh_b.py test_phan_tich_khong_xet_loai.py test_do_tien_ich_ai.py test_cham_nguoi_duyet.py test_do_presidio.py test_do_lai.py test_khoa_cau_hinh_lai.py test_thuc_nghiem.py test_thuc_nghiem_b2_b7.py test_thuc_nghiem_b5_b6_b8.py test_thuc_nghiem_b3.py test_thuc_nghiem_b4.py)
echo "== Backend"
(cd "$ROOT/backend" && "$PY" -m pytest -q -p no:cacheprovider -W ignore::DeprecationWarning)
if [ -d "$ROOT/web/node_modules" ]; then
  echo "== Web"
  (cd "$ROOT/web" && npx --no-install tsc --noEmit && npx --no-install vitest run --reporter=dot)
else
  echo "== Web: bỏ qua (chưa chạy npm ci trong web/)"
fi
echo "== Tất cả kiểm thử đều qua"
