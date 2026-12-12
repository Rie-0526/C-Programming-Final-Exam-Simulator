"""Entry point for the C language multiple-choice quiz."""

from __future__ import annotations

import argparse
import sys

from quiz.engine import ProgressStore, default_progress_path
from quiz.ui import configure_stdio, run_app


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="C 语言客观题终端刷题程序（答案由 AI 生成，仅供参考）"
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="关闭 ANSI 颜色",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="清除全部作答进度后退出",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio()
    args = build_parser().parse_args(argv)
    if args.reset:
        store = ProgressStore()
        store.reset()
        if store.last_error:
            print(f"重置失败：{store.last_error}", file=sys.stderr)
            return 1
        print(f"进度已清除：{default_progress_path()}")
        return 0
    return run_app(color=not args.no_color)


if __name__ == "__main__":
    raise SystemExit(main())
