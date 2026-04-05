#!/usr/bin/env python
import os
import tarfile
import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
BACKUP_DIR = PROJECT_ROOT / "backup"
TIMESTAMP = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
BACKUP_NAME = f"backup_{TIMESTAMP}.tar.gz"
BACKUP_PATH = BACKUP_DIR / BACKUP_NAME

# 要备份的目录和文件（相对于项目根目录）
BACKUP_ITEMS = [
    "manage.py",
    "requirements.txt",
    ".gitignore",
    "songguo_backend",
    "gis_app",
    "static",
    "templates",
]

# 要排除的目录/文件模式
EXCLUDE_PATTERNS = [
    "__pycache__",
    "*.pyc",
    ".DS_Store",
    ".git",
    "*.log",
    "backup",
]

def should_exclude(path):
    path_str = str(path)
    for pat in EXCLUDE_PATTERNS:
        if pat in path_str:
            return True
    return False

def collect_files(base_dir, items):
    files = []
    for item in items:
        full_path = base_dir / item
        if full_path.exists():
            if full_path.is_file():
                if not should_exclude(full_path):
                    files.append((full_path, item))
            elif full_path.is_dir():
                for root, dirs, filenames in os.walk(full_path):
                    # 排除目录
                    dirs[:] = [d for d in dirs if not should_exclude(os.path.join(root, d))]
                    for f in filenames:
                        file_path = Path(root) / f
                        if not should_exclude(file_path):
                            rel_path = file_path.relative_to(base_dir)
                            files.append((file_path, str(rel_path)))
    return files

def main():
    print(f"创建备份目录: {BACKUP_DIR}")
    BACKUP_DIR.mkdir(exist_ok=True)

    print(f"收集需要备份的文件...")
    files_to_backup = collect_files(PROJECT_ROOT, BACKUP_ITEMS)

    print(f"共收集到 {len(files_to_backup)} 个文件/目录，打包到 {BACKUP_PATH}")

    with tarfile.open(BACKUP_PATH, "w:gz") as tar:
        for full_path, arcname in files_to_backup:
            tar.add(full_path, arcname=arcname)

    print(f"备份完成！文件已保存到: {BACKUP_PATH}")
    print(f"文件大小: {BACKUP_PATH.stat().st_size / 1024:.2f} KB")

if __name__ == "__main__":
    main()