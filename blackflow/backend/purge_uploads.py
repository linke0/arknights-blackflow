"""清理过期原图：python purge_uploads.py --days 30 [--yes]

默认 dry-run（只统计不删）。加 --yes 才真正删除。
"""
import argparse

from database import SessionLocal
from storage import purge_old_uploads


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--yes", action="store_true", help="真正执行删除（默认只统计）")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        result = purge_old_uploads(db, args.days, dry_run=not args.yes)
    finally:
        db.close()

    print(f"截止时间：{result['cutoff']}｜候选 {result['candidates']} 条")
    if result["dry_run"]:
        print("dry-run：未删除任何数据。确认无误后加 --yes 执行。")
    else:
        print(f"已删除记录 {result['deleted_rows']} 条、文件 {result['deleted_files']} 个"
              f"（失败 {result['failed_files']}）")


if __name__ == "__main__":
    main()
