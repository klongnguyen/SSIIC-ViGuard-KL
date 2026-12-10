"""Test chỉ chạy với tệp đang được Git theo dõi (notebook của trưởng nhóm không nằm trong Git)."""
import subprocess
from pathlib import Path


def is_tracked(path: Path) -> bool:
    path = Path(path)
    if not path.exists():
        return False
    try:
        r = subprocess.run(["git", "ls-files", "--error-unmatch", path.name], cwd=path.parent,
                           capture_output=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return True  # không có git: dựa vào việc tệp có mặt
    return r.returncode == 0
