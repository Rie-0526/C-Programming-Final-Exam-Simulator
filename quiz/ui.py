"""Terminal user interface for the C language quiz."""

from __future__ import annotations

import os
import random
import re
import shutil
import sys
import unicodedata
from collections.abc import Iterable

from .data import ALL_QUESTIONS, SECTIONS, TOTAL_SCORE
from .engine import (
    PracticeSession,
    ProgressStore,
    compute_stats,
    first_unanswered_index,
    random_questions,
    wrong_questions,
)
from .models import LETTERS, Question, Section

# ---------------------------------------------------------------------------
# ANSI and text helpers
# ---------------------------------------------------------------------------

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
CYAN = "\033[36m"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


class UserExit(Exception):
    """Raised when the user presses Ctrl+C or closes stdin."""


def configure_stdio() -> None:
    """Use UTF-8 for the console so box-drawing characters render everywhere."""

    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleOutputCP(65001)
            kernel32.SetConsoleCP(65001)
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError, ValueError):
        pass


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


def char_width(char: str) -> int:
    if unicodedata.combining(char):
        return 0
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return 2
    return 1


def display_width(text: str) -> int:
    return sum(char_width(char) for char in strip_ansi(text))


def pad_display(text: str, width: int) -> str:
    return text + " " * max(0, width - display_width(text))


def truncate_display(text: str, width: int) -> str:
    if display_width(text) <= width:
        return text
    result: list[str] = []
    used = 0
    for char in text:
        width_here = char_width(char)
        if used + width_here > max(1, width - 1):
            break
        result.append(char)
        used += width_here
    return "".join(result) + "…"


def _wrap_paragraph(text: str, width: int) -> list[str]:
    """Wrap a paragraph by display width, breaking at spaces when possible."""

    width = max(1, width)
    if display_width(text) <= width:
        return [text]

    lines: list[str] = []
    current = ""
    current_width = 0
    last_space = -1

    for char in text:
        width_here = char_width(char)
        if current and current_width + width_here > width:
            if last_space > 0:
                left = current[:last_space].rstrip()
                right = current[last_space + 1 :].lstrip()
                lines.append(left)
                current = right
                current_width = display_width(current)
                last_space = current.rfind(" ") if " " in current else -1
            else:
                lines.append(current.rstrip())
                current = ""
                current_width = 0
                last_space = -1
        current += char
        current_width += width_here
        if char == " ":
            last_space = len(current) - 1

    if current or not lines:
        lines.append(current.rstrip())
    return lines


def wrap_display(text: str, width: int) -> list[str]:
    """Wrap text while respecting explicit newlines and CJK display width."""

    width = max(1, width)
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if paragraph == "":
            lines.append("")
        else:
            lines.extend(_wrap_paragraph(paragraph, width))
    return lines or [""]


def progress_bar(done: int, total: int, width: int = 12) -> str:
    if total <= 0:
        return "░" * width
    filled = max(0, min(width, round(done / total * width)))
    return "█" * filled + "░" * (width - filled)


def _enable_windows_ansi() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


class Terminal:
    def __init__(self, *, color: bool = True) -> None:
        self.is_tty = bool(sys.stdout.isatty() and sys.stdin.isatty())
        self.color = bool(color and self.is_tty and not os.environ.get("NO_COLOR"))
        columns = shutil.get_terminal_size((80, 24)).columns
        self.width = max(40, min(96, columns or 80))
        if self.color:
            _enable_windows_ansi()

    def style(self, text: str, *codes: str) -> str:
        if not self.color or not codes:
            return text
        return "".join(codes) + text + RESET

    def clear(self) -> None:
        if self.is_tty:
            sys.stdout.write("\033[2J\033[H")
            sys.stdout.flush()


# ---------------------------------------------------------------------------
# Rendering primitives
# ---------------------------------------------------------------------------


def card(
    term: Terminal,
    title: str,
    body: Iterable[str],
    *,
    title_color: str | None = None,
    border_color: str = CYAN,
) -> list[str]:
    """Build a width-aware card with a colored border."""

    width = term.width
    plain_title = strip_ansi(title)
    if display_width(plain_title) > width - 8:
        plain_title = truncate_display(plain_title, width - 8)
        title = plain_title
    title_text = term.style(title, title_color) if title_color else title
    dash_count = max(0, width - display_width(plain_title) - 5)
    top = (
        term.style("╭─ ", border_color)
        + title_text
        + term.style(" " + "─" * dash_count + "╮", border_color)
    )
    bottom = term.style("╰" + "─" * (width - 2) + "╯", border_color)
    inner = max(1, width - 4)
    lines = [top]
    for paragraph in body:
        if paragraph == "":
            lines.append(
                term.style("│ ", border_color)
                + " " * inner
                + term.style(" │", border_color)
            )
            continue
        paragraph = paragraph.replace("\t", "    ")
        if "\x1b[" in paragraph:
            # Pre-colored one-liners (status messages) should not be wrapped.
            padding = " " * max(0, inner - display_width(paragraph))
            lines.append(
                term.style("│ ", border_color)
                + paragraph
                + padding
                + term.style(" │", border_color)
            )
            continue
        for wrapped in wrap_display(paragraph, inner):
            padding = " " * max(0, inner - display_width(wrapped))
            lines.append(
                term.style("│ ", border_color)
                + wrapped
                + padding
                + term.style(" │", border_color)
            )
    lines.append(bottom)
    return lines


def print_card(
    term: Terminal,
    title: str,
    body: Iterable[str],
    *,
    title_color: str | None = None,
    border_color: str = CYAN,
) -> None:
    for line in card(term, title, body, title_color=title_color, border_color=border_color):
        print(line)


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise UserExit


def show_message(
    term: Terminal,
    title: str,
    body: Iterable[str],
    *,
    prompt: str = "按 Enter 返回 > ",
    title_color: str | None = None,
) -> None:
    term.clear()
    print_card(term, title, body, title_color=title_color)
    print()
    ask(prompt)


# ---------------------------------------------------------------------------
# Menu and statistics
# ---------------------------------------------------------------------------


def render_menu(term: Terminal, store: ProgressStore, notice: str | None = None) -> None:
    term.clear()
    print_card(
        term,
        "C 语言客观题 · 刷题终端",
        [
            f"共 {len(ALL_QUESTIONS)} 题 · {TOTAL_SCORE} 分",
            "答案与解析由 AI 生成，仅供学习参考。",
        ],
        title_color=BOLD + CYAN,
    )
    print()

    section_lines: list[str] = []
    for index, section in enumerate(SECTIONS, start=1):
        stats = compute_stats(section.questions, store)
        if term.width < 70:
            line = (
                f"[{index}] {pad_display(section.title, 10)} "
                f"{stats.answered:>2}/{stats.total:<2}  正确 {stats.correct:<2}"
            )
        else:
            line = (
                f"[{index}] {pad_display(section.title, 10)} "
                f"{progress_bar(stats.answered, stats.total, 12)} "
                f"{stats.answered:>2}/{stats.total:<2}  "
                f"正确 {stats.correct:<2}  {stats.score:>3}/{stats.max_score} 分"
            )
        section_lines.append(line)
    print_card(term, "章节练习", section_lines)
    print()

    wrong_count = len(wrong_questions(store))
    print_card(
        term,
        "更多",
        [
            "[8] 随机练习             10 / 20 / 50 / 全部",
            f"[9] 错题重练             当前 {wrong_count} 题",
            "[S] 学习统计 / 重置进度",
            "[0] 退出",
        ],
    )
    print()
    if notice:
        print(term.style("! " + notice, YELLOW))
        print()
    if store.last_error:
        print(term.style("! 进度保存失败：" + store.last_error, YELLOW))
        print()


def render_stats(term: Terminal, store: ProgressStore) -> None:
    overall = compute_stats(ALL_QUESTIONS, store)
    wrong_count = len(wrong_questions(store))
    term.clear()
    print_card(
        term,
        "学习统计",
        [
            f"总进度    {progress_bar(overall.answered, overall.total, 16)} "
            f"{overall.answered}/{overall.total}（{overall.progress:.1f}%）",
            f"正确率    {overall.accuracy:.1f}%（{overall.correct}/{overall.answered}）",
            f"总得分    {overall.score}/{overall.max_score}",
            f"错题数量  {wrong_count} 题",
        ],
        title_color=BOLD + CYAN,
    )
    print()
    section_lines = []
    for section in SECTIONS:
        stats = compute_stats(section.questions, store)
        section_lines.append(
            f"{pad_display(section.title, 10)} "
            f"{progress_bar(stats.answered, stats.total, 10)} "
            f"{stats.answered:>2}/{stats.total:<2}  "
            f"正确 {stats.correct:<2}  {stats.score:>3}/{stats.max_score} 分"
        )
    print_card(term, "按章节", section_lines)
    print()
    print(term.style("R 重置进度 · Enter 返回主菜单", DIM))


def run_stats(term: Terminal, store: ProgressStore) -> bool:
    """Show statistics. Return True when progress was reset."""

    while True:
        render_stats(term, store)
        raw = ask("命令 > ")
        if raw == "":
            return False
        if raw.lower() != "r":
            continue
        confirmation = ask("确认重置所有作答记录？输入 YES 确认 > ")
        if confirmation.lower() in ("yes", "y", "是"):
            store.reset()
            if store.last_error:
                show_message(
                    term,
                    "重置失败",
                    [f"无法删除进度文件：{store.last_error}"],
                    title_color=RED,
                )
                return False
            show_message(
                term,
                "进度已重置",
                ["所有作答记录、得分和错题本均已清除。"],
                title_color=GREEN,
            )
            return True


# ---------------------------------------------------------------------------
# Question session
# ---------------------------------------------------------------------------


def _question_body(question: Question, *, redo: bool, last_choice: int | None) -> list[str]:
    body: list[str] = []
    meta = f"分值：{question.score} 分"
    if question.source:
        meta += f"    来源：{question.source}"
    body.extend([meta, "", question.stem])
    if question.code:
        body.extend(["", "代码："])
        body.extend("    " + line for line in question.code.splitlines())
    body.append("")
    for index, option in enumerate(question.options):
        option_lines = option.split("\n") or [""]
        body.append(f"  {LETTERS[index]}. {option_lines[0]}")
        for extra in option_lines[1:]:
            body.append(f"     {extra}")
    if redo and last_choice is not None:
        body.extend(["", f"（正在重做，上次选择：{LETTERS[last_choice]}）"])
    return body


def render_session(
    term: Terminal,
    session: PracticeSession,
    store: ProgressStore,
    *,
    show_feedback: bool,
    choice: int | None,
    from_session: bool,
    redo: bool,
    notice: str | None = None,
) -> None:
    question = session.current
    stats = session.stats()
    term.clear()

    header_body = [
        f"位置 {session.index + 1}/{session.count}    "
        f"{progress_bar(stats.answered, session.count, 14)}",
        f"本会话：已答 {stats.answered}/{session.count} · 正确 {stats.correct} · "
        f"得分 {stats.score}/{stats.max_score}",
    ]
    if session.title == "错题重练":
        header_body.append(f"剩余错题：{len(wrong_questions(store))} 题")
    print_card(
        term,
        f"{session.title} · 第 {session.index + 1}/{session.count} 题",
        header_body,
        title_color=BOLD + CYAN,
    )
    print()

    print_card(
        term,
        f"题目 · {question.score} 分",
        _question_body(
            question,
            redo=redo and not show_feedback,
            last_choice=store.last_choice(question.id),
        ),
        title_color=BOLD,
    )
    print()

    if show_feedback and choice is not None:
        is_correct = choice == question.answer
        status = "✓ 回答正确" if is_correct else "✗ 回答错误"
        color = GREEN if is_correct else RED
        feedback_body = [
            term.style(status, BOLD, color),
            f"你的选择：{LETTERS[choice]}    AI 参考答案：{question.answer_letter}",
            "",
            f"解析：{question.explanation}",
        ]
        if question.note:
            feedback_body.extend(["", f"说明：{question.note}"])
        print_card(
            term,
            "AI 参考答案" if from_session else "上次作答结果",
            feedback_body,
            title_color=color,
            border_color=color,
        )
        print()

    if notice:
        print(term.style("! " + notice, YELLOW))
        print()
    if show_feedback:
        hint = "Enter/N 下一题 · P 上一题 · R 重做 · M 菜单 · Q 退出"
    else:
        allowed = LETTERS[: len(question.options)]
        hint = (
            f"输入 {allowed[0]}-{allowed[-1]} 作答 · S 跳过 · P 上一题 · "
            "N 下一题 · M 菜单 · Q 退出"
        )
    print(term.style(hint, DIM))
    print(term.style("答案与解析由 AI 生成，仅供参考。", DIM))


def show_summary(term: Terminal, session: PracticeSession, store: ProgressStore) -> None:
    stats = session.stats()
    overall = compute_stats(session.questions, store)
    term.clear()
    body: list[str] = []
    if stats.answered == 0:
        body.append("本次没有作答。")
    else:
        body.extend(
            [
                f"本会话作答：{stats.answered}/{session.count} 题",
                f"答对：{stats.correct} 题 · 正确率：{stats.accuracy:.1f}%",
                f"本会话得分：{stats.score}/{stats.max_score}",
            ]
        )
    body.extend(
        [
            "",
            f"当前题目总进度：{overall.answered}/{overall.total} 题已答，"
            f"正确 {overall.correct} 题",
        ]
    )
    if session.title == "错题重练":
        body.append(f"剩余错题：{len(wrong_questions(store))} 题")
    print_card(term, "练习小结", body, title_color=BOLD + GREEN)
    print()
    ask("按 Enter 返回主菜单 > ")


def run_session(
    term: Terminal,
    session: PracticeSession,
    store: ProgressStore,
    *,
    force_answer_stored: bool = False,
) -> str:
    """Run one practice session. Return ``"menu"`` or ``"quit"``.

    When ``force_answer_stored`` is true, questions answered in an earlier
    session are presented for a fresh answer instead of showing the old result.
    This is used by random practice and wrong-question review.
    """

    redo = False
    notice: str | None = None

    while True:
        question = session.current
        if question.id in session.answers:
            choice: int | None = session.answers[question.id]
            from_session = True
        elif store.is_answered(question.id):
            choice = store.last_choice(question.id)
            from_session = False
        else:
            choice = None
            from_session = False

        show_feedback = (
            choice is not None
            and not redo
            and not (force_answer_stored and not from_session)
        )
        render_session(
            term,
            session,
            store,
            show_feedback=show_feedback,
            choice=choice,
            from_session=from_session,
            redo=redo,
            notice=notice,
        )
        notice = None

        if show_feedback:
            raw = ask("按 Enter 继续（也可输入命令）> ")
            command = raw.lower()
            if command in ("", "n"):
                if session.next():
                    redo = False
                    continue
                show_summary(term, session, store)
                return "menu"
            if command == "p":
                if not session.previous():
                    notice = "已经是第一题。"
                else:
                    redo = False
                continue
            if command == "s":
                if session.next():
                    redo = False
                else:
                    show_summary(term, session, store)
                    return "menu"
                continue
            if command == "r":
                redo = True
                continue
            if command == "m":
                show_summary(term, session, store)
                return "menu"
            if command == "q":
                return "quit"
            notice = "无效命令。可输入 Enter/N、P、R、M 或 Q。"
            continue

        allowed = LETTERS[: len(question.options)]
        raw = ask(f"你的答案（{allowed[0]}-{allowed[-1]}）> ")
        command = raw.lower()
        if command == "":
            notice = "请输入选项字母，例如 A。"
            continue
        if command == "p":
            if not session.previous():
                notice = "已经是第一题。"
            else:
                redo = False
            continue
        if command in ("n", "s"):
            if session.next():
                redo = False
            else:
                show_summary(term, session, store)
                return "menu"
            continue
        if command == "m":
            show_summary(term, session, store)
            return "menu"
        if command == "q":
            return "quit"

        if len(command) == 1 and command.upper() in allowed:
            index = LETTERS.index(command.upper())
            session.select(index)
            redo = False
            if store.last_error:
                notice = "进度保存失败：" + store.last_error
            continue
        notice = f"无效选项。请输入 {allowed[0]}-{allowed[-1]}，或 S/P/N/M/Q。"


def start_section(term: Terminal, store: ProgressStore, section: Section) -> str:
    start_index = first_unanswered_index(section.questions, store)
    session = PracticeSession(
        section.title,
        section.questions,
        store,
        start_index=start_index,
    )
    return run_session(term, session, store)


def choose_random_count(term: Terminal) -> int | None:
    while True:
        term.clear()
        print_card(
            term,
            "随机练习",
            [
                "[1] 10 题",
                "[2] 20 题",
                "[3] 50 题",
                f"[4] 全部 {len(ALL_QUESTIONS)} 题",
                "[5] 自定义题数",
                "",
                "Enter 返回。",
            ],
            title_color=BOLD + CYAN,
        )
        print()
        raw = ask("题数选择 > ")
        if raw == "":
            return None
        mapping = {"1": 10, "2": 20, "3": 50, "4": len(ALL_QUESTIONS)}
        if raw in mapping:
            return mapping[raw]
        if raw == "5":
            custom = ask(f"输入题数（1-{len(ALL_QUESTIONS)}）> ")
            if custom.isdigit() and 1 <= int(custom) <= len(ALL_QUESTIONS):
                return int(custom)
        show_message(
            term,
            "输入有误",
            [f"请输入 1-5 选择题数，自定义范围为 1-{len(ALL_QUESTIONS)}。"],
            title_color=YELLOW,
        )


def start_random(term: Terminal, store: ProgressStore) -> str:
    count = choose_random_count(term)
    if count is None:
        return "menu"
    questions = list(random_questions(count))
    session = PracticeSession("随机练习", questions, store)
    return run_session(term, session, store, force_answer_stored=True)


def start_wrong_review(term: Terminal, store: ProgressStore) -> str:
    questions = list(wrong_questions(store))
    if not questions:
        show_message(
            term,
            "错题重练",
            ["当前没有错题。先去做几道题吧！"],
            title_color=GREEN,
        )
        return "menu"
    random.shuffle(questions)
    session = PracticeSession("错题重练", questions, store)
    return run_session(term, session, store, force_answer_stored=True)


# ---------------------------------------------------------------------------
# Application entry
# ---------------------------------------------------------------------------


def run_app(*, color: bool = True) -> int:
    configure_stdio()
    term = Terminal(color=color)
    store = ProgressStore()
    notice = store.load_warning

    try:
        while True:
            render_menu(term, store, notice)
            raw = ask("请选择 > ")
            notice = None
            command = raw.lower()
            if command in ("0", "q", "quit", "exit"):
                break
            if command in ("1", "2", "3", "4", "5", "6", "7"):
                section = SECTIONS[int(command) - 1]
                if start_section(term, store, section) == "quit":
                    break
                continue
            if command == "8":
                if start_random(term, store) == "quit":
                    break
                continue
            if command == "9":
                if start_wrong_review(term, store) == "quit":
                    break
                continue
            if command == "s":
                if run_stats(term, store):
                    notice = "进度已重置。"
                continue
            notice = "无效选项，请输入 0-9 或 S。"
    except UserExit:
        print("已退出。")
        return 0
    return 0
