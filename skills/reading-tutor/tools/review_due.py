#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""读书私教：扫描到期复习、建档排期、记录成绩与回炉。仅用 Python 标准库，时区 Asia/Shanghai。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")
ROOT = Path(__file__).resolve().parent.parent
BOOKS_DIR = ROOT / "books"
STAGES = ("1", "3", "7", "30")
STAGE_DAYS = {"1": 1, "3": 3, "7": 7, "30": 30}
STAGE_LABEL = {
    "1": "第1天复习",
    "3": "第3天复习",
    "7": "第7天复习",
    "30": "第30天复习",
    "remedial": "回炉重考",
    "completed": "已完成",
}


def today_sh() -> date:
    return datetime.now(TZ).date()


def now_iso() -> str:
    return datetime.now(TZ).replace(microsecond=0).isoformat()


def parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def iso(d: date | None) -> str | None:
    return d.isoformat() if d else None


def die(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def validate_slug(slug: str) -> str:
    if not slug or slug.strip() != slug:
        die("slug 不能为空，且首尾不能有空格。")
    if slug in {".", ".."} or "/" in slug or "\\" in slug or ".." in slug:
        die(f"非法 slug：{slug}")
    return slug


def book_dir(slug: str) -> Path:
    return BOOKS_DIR / validate_slug(slug)


def meta_path(slug: str) -> Path:
    return book_dir(slug) / "meta.json"


def load_meta(slug: str) -> dict[str, Any]:
    path = meta_path(slug)
    if not path.is_file():
        die(f"找不到书籍档案：{path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        die(f"meta.json 无法解析（{path}）：{exc}")
    if not isinstance(data, dict):
        die(f"meta.json 格式错误：{path}")
    return data


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def save_meta(meta: dict[str, Any]) -> None:
    meta["updated_at"] = now_iso()
    path = meta_path(meta["slug"])
    atomic_write(path, json.dumps(meta, ensure_ascii=False, indent=2) + "\n")


def iter_books() -> list[dict[str, Any]]:
    if not BOOKS_DIR.is_dir():
        return []
    books: list[dict[str, Any]] = []
    for path in sorted(BOOKS_DIR.iterdir()):
        if path.name.startswith(".") or not path.is_dir():
            continue
        meta_file = path / "meta.json"
        if not meta_file.is_file():
            print(f"跳过无 meta.json 的目录：{path}", file=sys.stderr)
            continue
        try:
            data = json.loads(meta_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"跳过无法解析的 meta.json（{meta_file}）：{exc}", file=sys.stderr)
            continue
        if isinstance(data, dict):
            data.setdefault("slug", path.name)
            books.append(data)
    return books


def split_weak(raw: str | None) -> list[str]:
    if not raw:
        return []
    items: list[str] = []
    seen: set[str] = set()
    for part in raw.split(","):
        item = part.strip()
        if item and item not in seen:
            items.append(item)
            seen.add(item)
    return items


def merge_weak(existing: list[str] | None, incoming: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for item in list(existing or []) + list(incoming):
        text = str(item).strip()
        if text and text not in seen:
            result.append(text)
            seen.add(text)
    return result


def next_stage(stage: str) -> str | None:
    if stage not in STAGES:
        return None
    idx = STAGES.index(stage)
    if idx + 1 < len(STAGES):
        return STAGES[idx + 1]
    return None


def compute_schedule(start: date) -> dict[str, str]:
    return {stage: (start + timedelta(days=STAGE_DAYS[stage])).isoformat() for stage in STAGES}


def ensure_future_date(scheduled: date | None, today: date, days: int) -> date:
    if scheduled is None or scheduled <= today:
        return today + timedelta(days=days)
    return scheduled


def stage_label(stage: str) -> str:
    return STAGE_LABEL.get(stage, stage)


def init_templates(slug: str, title: str, author: str, source: str, studied_on: date, schedule: dict[str, str]) -> None:
    folder = book_dir(slug)
    folder.mkdir(parents=True, exist_ok=True)
    date_s = studied_on.isoformat()
    schedule_lines = "\n".join(f"- 第{stage}天：{schedule[stage]}" for stage in STAGES)

    study_guide = f"""# 《{title}》精讲笔记

- 作者：{author}
- 来源：{source}
- 学习日期：{date_s}（Asia/Shanghai）
- 档案 slug：`{slug}`

## 全书骨架（约 5 分钟）

- 一句话母题：
- 作者核心问题：
- 全书结构图：
- 核心论点（3–5 条）：
  1.
  2.
  3.

## 分块精讲（约 25 分钟）

### 模块 1

- 核心原理：
- 底层机制 / 模型：
- 场景举例：
- 常见误区：

### 模块 2

- 核心原理：
- 底层机制 / 模型：
- 场景举例：
- 常见误区：

### 模块 3

- 核心原理：
- 底层机制 / 模型：
- 场景举例：
- 常见误区：

## 串讲与行动清单（约 5 分钟）

- 主线：
- 行动 1：
- 行动 2：
- 行动 3：
"""

    mastery_map = f"""# 《{title}》知识地图

| 知识点 | 所属模块 | 状态 | 最近测验 | 下次复习 | 备注 |
|--------|----------|------|----------|----------|------|
|        |          | 未测 |          | {schedule['1']} |      |

## 间隔排期

{schedule_lines}

## 统计

- 知识点总数：0
- 已掌握：0
- 待复习：0
- 薄弱点：无
"""

    review_log = f"""# 《{title}》复习记录

学习日期：{date_s}（Asia/Shanghai）

间隔排期：

{schedule_lines}

（以下按时间追加）
"""

    atomic_write(folder / "study-guide.md", study_guide)
    atomic_write(folder / "mastery-map.md", mastery_map)
    atomic_write(folder / "review-log.md", review_log)


def cmd_init(args: argparse.Namespace) -> None:
    slug = validate_slug(args.init)
    if not args.title or not args.author or not args.source:
        die("--init 必须同时提供 --title、--author、--source。")
    folder = book_dir(slug)
    if (folder / "meta.json").exists():
        die(f"书籍已存在，拒绝覆盖：{folder}")

    studied_on = today_sh()
    schedule = compute_schedule(studied_on)
    meta = {
        "slug": slug,
        "title": args.title,
        "author": args.author,
        "source": args.source,
        "status": "reviewing",
        "studied_on": studied_on.isoformat(),
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "current_stage": "1",
        "next_review_date": schedule["1"],
        "schedule": schedule,
        "completed_stages": [],
        "weak_items": [],
        "remedial": {
            "active": False,
            "due": None,
            "weak_items": [],
            "origin_stage": None,
        },
        "mastery": {
            "last_score": None,
            "reviews_passed": 0,
            "reviews_failed": 0,
        },
        "reviews": [],
    }
    folder.mkdir(parents=True, exist_ok=True)
    init_templates(slug, args.title, args.author, args.source, studied_on, schedule)
    save_meta(meta)
    print(f"已建档：《{args.title}》 → {folder}")
    print(f"学习日：{studied_on.isoformat()}（Asia/Shanghai）")
    for stage in STAGES:
        print(f"  第{stage}天复习：{schedule[stage]}")


def collect_tasks(meta: dict[str, Any], today: date) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    due: list[dict[str, Any]] = []
    upcoming: list[dict[str, Any]] = []
    horizon = today + timedelta(days=3)
    title = meta.get("title") or meta.get("slug")
    slug = meta.get("slug")
    author = meta.get("author") or ""
    weak_all = list(meta.get("weak_items") or [])

    remedial = meta.get("remedial") or {}
    if remedial.get("active") and remedial.get("due"):
        rdate = parse_date(remedial["due"])
        item = {
            "slug": slug,
            "title": title,
            "author": author,
            "kind": "remedial",
            "stage": "remedial",
            "due_date": rdate.isoformat() if rdate else remedial["due"],
            "weak_items": list(remedial.get("weak_items") or weak_all),
            "origin_stage": remedial.get("origin_stage"),
        }
        if rdate and rdate <= today:
            item["overdue_days"] = (today - rdate).days
            due.append(item)
        elif rdate and today < rdate <= horizon:
            item["days_ahead"] = (rdate - today).days
            upcoming.append(item)

    next_date = parse_date(meta.get("next_review_date"))
    status = meta.get("status")
    current = meta.get("current_stage")
    if status != "completed" and current and current != "completed" and next_date:
        item = {
            "slug": slug,
            "title": title,
            "author": author,
            "kind": "regular",
            "stage": current,
            "due_date": next_date.isoformat(),
            "weak_items": weak_all,
        }
        if next_date <= today:
            item["overdue_days"] = (today - next_date).days
            due.append(item)
        elif today < next_date <= horizon:
            item["days_ahead"] = (next_date - today).days
            upcoming.append(item)

    return due, upcoming


def sort_due(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=lambda x: (x.get("due_date") or "", 0 if x.get("kind") == "remedial" else 1, x.get("slug") or ""))


def sort_upcoming(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=lambda x: (x.get("due_date") or "", 0 if x.get("kind") == "remedial" else 1, x.get("slug") or ""))


def cmd_list(as_json: bool) -> None:
    today = today_sh()
    due: list[dict[str, Any]] = []
    upcoming: list[dict[str, Any]] = []
    for meta in iter_books():
        d, u = collect_tasks(meta, today)
        due.extend(d)
        upcoming.extend(u)
    due = sort_due(due)
    upcoming = sort_upcoming(upcoming)
    payload = {
        "today": today.isoformat(),
        "timezone": "Asia/Shanghai",
        "due": due,
        "upcoming": upcoming,
    }
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return

    print(f"今天：{today.isoformat()}（Asia/Shanghai）")
    print()
    if not due:
        print("今日无到期复习。")
    else:
        print("到期 / 已逾期：")
        for item in due:
            overdue = item.get("overdue_days") or 0
            lag = "今天到期" if overdue == 0 else f"逾期 {overdue} 天"
            weak = "、".join(item.get("weak_items") or []) or "无"
            origin = item.get("origin_stage")
            extra = f"（针对第{origin}天）" if item["kind"] == "remedial" and origin else ""
            print(
                f"- 《{item['title']}》（{item['slug']}）  {stage_label(item['stage'])}{extra}  "
                f"{item['due_date']}  {lag}  薄弱：{weak}"
            )

    print()
    if not upcoming:
        print("未来 3 天无预告。")
    else:
        print("未来 3 天预告：")
        for item in upcoming:
            weak = "、".join(item.get("weak_items") or [])
            weak_s = f"  薄弱：{weak}" if weak else ""
            ahead = item.get("days_ahead")
            origin = item.get("origin_stage")
            extra = f"（针对第{origin}天）" if item["kind"] == "remedial" and origin else ""
            print(
                f"- {item['due_date']}（{ahead} 天后）  《{item['title']}》  "
                f"{stage_label(item['stage'])}{extra}{weak_s}"
            )


def append_review_log(meta: dict[str, Any], entry: dict[str, Any]) -> None:
    path = book_dir(meta["slug"]) / "review-log.md"
    if not path.exists():
        path.write_text(f"# 《{meta.get('title') or meta['slug']}》复习记录\n\n", encoding="utf-8")

    stage = entry["stage"]
    heading = stage_label(stage)
    if stage == "remedial" and entry.get("origin_stage"):
        heading = f"回炉重考（针对第{entry['origin_stage']}天）"

    if entry["passed"]:
        result = "通过，推进下一阶段" if stage != "remedial" else "通过，薄弱点清零"
        if stage != "remedial" and entry.get("next_stage") == "completed":
            result = "通过，全部间隔已完成"
        if stage == "remedial" and entry.get("book_completed"):
            result = "通过，全部间隔已完成"
    else:
        result = "未通过，次日回炉；原节奏保留"

    weak = "、".join(entry.get("weak_items") or []) or "无"
    lines = [
        "",
        f"## {entry['date']} · {heading}",
        "",
        f"- 得分：{entry['score']} / 100",
        f"- 结果：{result}",
        f"- 薄弱点：{weak}",
        f"- 简评：{entry.get('notes') or '无'}",
    ]
    if entry.get("remedial_due"):
        lines.append(f"- 回炉日期：{entry['remedial_due']}")
    if entry.get("next_review_date") and entry.get("next_stage") and entry["next_stage"] != "completed":
        lines.append(f"- 原节奏下次：{entry['next_review_date']} {stage_label(entry['next_stage'])}")
    elif entry.get("next_review_date") and entry.get("passed") and entry.get("next_stage") not in {None, "completed"}:
        lines.append(f"- 下次复习：{entry['next_review_date']} {stage_label(entry['next_stage'])}")
    if entry.get("book_completed"):
        lines.append("- 状态：已完成全部 1/3/7/30 天间隔")
    lines.append("")
    with path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def maybe_complete(meta: dict[str, Any], today: date) -> bool:
    completed = set(meta.get("completed_stages") or [])
    missing = [stage for stage in STAGES if stage not in completed]
    if (meta.get("remedial") or {}).get("active"):
        return False
    if not missing:
        meta["status"] = "completed"
        meta["current_stage"] = "completed"
        meta["next_review_date"] = None
        return True
    # 正规节奏已走完，且没有回炉任务时，补排仍未通过的阶段。
    if "30" in completed and not meta.get("next_review_date"):
        stage = missing[0]
        due = (today + timedelta(days=1)).isoformat()
        meta.setdefault("schedule", {})[stage] = due
        meta["status"] = "reviewing"
        meta["current_stage"] = stage
        meta["next_review_date"] = due
    return False


def cmd_record_review(args: argparse.Namespace) -> None:
    slug = validate_slug(args.record_review)
    stage = args.stage
    if stage not in STAGES and stage != "remedial":
        die("--stage 必须是 1、3、7、30 或 remedial。")
    score = args.score
    if score < 0 or score > 100:
        die("--score 必须是 0–100 的整数。")

    weak = split_weak(args.weak)
    passed = score >= 80 and not weak
    today = today_sh()
    meta = load_meta(slug)
    notes = args.notes or ""

    origin_stage = None
    if stage == "remedial":
        origin_stage = (meta.get("remedial") or {}).get("origin_stage") or meta.get("current_stage")
        if origin_stage not in STAGES:
            origin_stage = "1"

    # 更新掌握统计
    mastery = meta.setdefault("mastery", {})
    mastery["last_score"] = score
    if passed:
        mastery["reviews_passed"] = int(mastery.get("reviews_passed") or 0) + 1
    else:
        mastery["reviews_failed"] = int(mastery.get("reviews_failed") or 0) + 1

    book_completed = False
    next_review_date = meta.get("next_review_date")
    next_stg = meta.get("current_stage")

    if stage == "remedial":
        if passed:
            completed = list(meta.get("completed_stages") or [])
            if origin_stage not in completed:
                completed.append(origin_stage)
                meta["completed_stages"] = completed
            meta["weak_items"] = []
            meta["remedial"] = {
                "active": False,
                "due": None,
                "weak_items": [],
                "origin_stage": None,
            }
        else:
            merged = merge_weak(meta.get("weak_items"), weak)
            meta["weak_items"] = merged
            meta["remedial"] = {
                "active": True,
                "due": (today + timedelta(days=1)).isoformat(),
                "weak_items": merged,
                "origin_stage": origin_stage,
            }
            # 保留原节奏：不改 current_stage / next_review_date / schedule
    else:
        if passed:
            completed = list(meta.get("completed_stages") or [])
            if stage not in completed:
                completed.append(stage)
                meta["completed_stages"] = completed
            # 其他阶段通过不能代替当前待回炉阶段。
            pending = meta.get("remedial") or {}
            if not pending.get("active") or pending.get("origin_stage") == stage:
                meta["weak_items"] = []
                meta["remedial"] = {
                    "active": False,
                    "due": None,
                    "weak_items": [],
                    "origin_stage": None,
                }
            if meta.get("current_stage") in {None, stage}:
                # 第 30 天通过后由完成检查决定结项或补排。
                nxt = None if "30" in completed else next_stage(stage)
                if nxt is None:
                    meta["next_review_date"] = None
                    meta["status"] = "reviewing"
                else:
                    sched = meta.setdefault("schedule", compute_schedule(parse_date(meta["studied_on"]) or today))
                    nxt_date = ensure_future_date(parse_date(sched.get(nxt)), today, STAGE_DAYS[nxt])
                    sched[nxt] = nxt_date.isoformat()
                    # 若后续日期已过期，一并从今天重算
                    for later in STAGES[STAGES.index(nxt) + 1 :]:
                        later_date = parse_date(sched.get(later))
                        if later_date is None or later_date <= nxt_date:
                            later_date = nxt_date + timedelta(days=STAGE_DAYS[later] - STAGE_DAYS[nxt])
                        if later_date <= today:
                            later_date = today + timedelta(days=STAGE_DAYS[later])
                        sched[later] = later_date.isoformat()
                    meta["schedule"] = sched
                    meta["current_stage"] = nxt
                    meta["next_review_date"] = nxt_date.isoformat()
                    meta["status"] = "reviewing"
                    next_stg = nxt
                    next_review_date = nxt_date.isoformat()
            else:
                # 补考已错过的较早阶段：只记通过，不改下一预约
                next_stg = meta.get("current_stage")
                next_review_date = meta.get("next_review_date")
        else:
            merged = merge_weak(meta.get("weak_items"), weak)
            meta["weak_items"] = merged
            meta["remedial"] = {
                "active": True,
                "due": (today + timedelta(days=1)).isoformat(),
                "weak_items": merged,
                "origin_stage": stage,
            }
            # 保留原节奏：当前阶段若已考过，预约挪到下一间隔的原定日期，但不把本阶段记入已通过
            if meta.get("current_stage") == stage:
                nxt = next_stage(stage)
                if nxt is None:
                    # 第 30 天未过：不再预约正规间隔，只走回炉
                    meta["next_review_date"] = None
                    next_stg = stage
                    next_review_date = None
                else:
                    sched = meta.setdefault("schedule", {})
                    nxt_date = parse_date(sched.get(nxt))
                    # 原定日期若已过或就是今天，仍尽量保留；若已过去则保持原日期供预告/逾期展示
                    # 但今天刚考完第 N 天，不应把下一间隔写成今天。
                    if nxt_date is None:
                        studied = parse_date(meta.get("studied_on")) or today
                        nxt_date = studied + timedelta(days=STAGE_DAYS[nxt])
                        if nxt_date <= today:
                            nxt_date = today + timedelta(days=STAGE_DAYS[nxt] - STAGE_DAYS[stage])
                            if nxt_date <= today:
                                nxt_date = today + timedelta(days=1)
                        sched[nxt] = nxt_date.isoformat()
                    meta["current_stage"] = nxt
                    meta["next_review_date"] = nxt_date.isoformat()
                    next_stg = nxt
                    next_review_date = nxt_date.isoformat()
            else:
                next_stg = meta.get("current_stage")
                next_review_date = meta.get("next_review_date")
            meta["status"] = "reviewing"

    if passed:
        book_completed = maybe_complete(meta, today)
        next_stg = meta.get("current_stage")
        next_review_date = meta.get("next_review_date")
    pending = meta.get("remedial") or {}
    entry = {
        "date": today.isoformat(),
        "recorded_at": now_iso(),
        "stage": stage,
        "origin_stage": origin_stage,
        "score": score,
        "passed": passed,
        "weak_items": weak if not passed else [],
        "notes": notes,
        "remedial_due": pending.get("due") if pending.get("active") else None,
        "next_stage": next_stg,
        "next_review_date": next_review_date,
        "book_completed": book_completed,
    }
    meta.setdefault("reviews", []).append(entry)
    save_meta(meta)
    append_review_log(meta, entry)

    title = meta.get("title") or slug
    print(f"已记录：《{title}》  {stage_label(stage)}  得分 {score}  {'通过' if passed else '未通过'}")
    if not passed:
        print(f"次日回炉：{meta['remedial']['due']}  薄弱：{'、'.join(meta['weak_items']) or '无'}")
        if next_review_date:
            print(f"原节奏下次：{next_review_date}  {stage_label(next_stg)}")
        elif stage == "30" or origin_stage == "30":
            print("原节奏已走到第 30 天，未通过则只安排回炉，不再预约新的正规间隔。")
    elif book_completed:
        print("全部 1/3/7/30 天间隔已完成。")
    else:
        if next_review_date:
            print(f"下次复习：{next_review_date}  {stage_label(next_stg)}")
        if pending.get("active"):
            weak_text = "、".join(pending.get("weak_items") or []) or "无"
            print(f"仍待回炉：{pending.get('due')}  薄弱：{weak_text}")


def shift_date(value: date | None, today: date, days: int) -> date | None:
    if value is None:
        return None
    if value <= today:
        return today + timedelta(days=days)
    return value + timedelta(days=days)


def cmd_postpone(args: argparse.Namespace) -> None:
    slug = validate_slug(args.postpone)
    days = args.days if args.days is not None else 1
    if days < 1:
        die("--days 必须是正整数。")
    today = today_sh()
    meta = load_meta(slug)
    if meta.get("status") == "completed" and not (meta.get("remedial") or {}).get("active"):
        die(f"《{meta.get('title') or slug}》已完成且无回炉任务，无需顺延。")

    changes: list[str] = []
    remedial = meta.get("remedial") or {}
    if remedial.get("active") and remedial.get("due"):
        old = remedial["due"]
        new = shift_date(parse_date(old), today, days)
        remedial["due"] = iso(new)
        meta["remedial"] = remedial
        changes.append(f"回炉：{old} → {remedial['due']}")

    old_next = meta.get("next_review_date")
    if old_next:
        new_next = shift_date(parse_date(old_next), today, days)
        meta["next_review_date"] = iso(new_next)
        changes.append(f"下次正规复习：{old_next} → {meta['next_review_date']}")

    completed = set(meta.get("completed_stages") or [])
    current = meta.get("current_stage")
    sched = meta.setdefault("schedule", {})
    for stage in STAGES:
        if stage in completed:
            continue
        old = sched.get(stage)
        if not old:
            continue
        old_d = parse_date(old)
        # 已通过或已考过、当前预约已经往后走的阶段，不再改历史排期
        if current in STAGES and STAGES.index(stage) < STAGES.index(current):
            continue
        new_d = shift_date(old_d, today, days)
        if iso(new_d) != old:
            sched[stage] = iso(new_d)
            changes.append(f"第{stage}天排期：{old} → {sched[stage]}")
    # 让 next_review_date 与当前阶段排期对齐（若仍有正规预约）
    if meta.get("current_stage") in STAGES and sched.get(meta["current_stage"]):
        if meta.get("next_review_date"):
            meta["next_review_date"] = sched[meta["current_stage"]]

    if not changes:
        die("没有可顺延的复习日期。")

    meta["status"] = "reviewing" if meta.get("status") != "completed" else meta["status"]
    save_meta(meta)
    print(f"已将《{meta.get('title') or slug}》顺延 {days} 天：")
    for line in changes:
        print(f"  {line}")


def mastery_percent(meta: dict[str, Any]) -> int:
    completed = [s for s in (meta.get("completed_stages") or []) if s in STAGES]
    return int(round(len(set(completed)) / len(STAGES) * 100))


def cmd_status(as_json: bool) -> None:
    today = today_sh()
    books = iter_books()
    rows: list[dict[str, Any]] = []
    for meta in books:
        remedial = meta.get("remedial") or {}
        rows.append(
            {
                "slug": meta.get("slug"),
                "title": meta.get("title"),
                "author": meta.get("author"),
                "source": meta.get("source"),
                "status": meta.get("status"),
                "studied_on": meta.get("studied_on"),
                "current_stage": meta.get("current_stage"),
                "next_review_date": meta.get("next_review_date"),
                "completed_stages": list(meta.get("completed_stages") or []),
                "mastery_percent": mastery_percent(meta),
                "last_score": (meta.get("mastery") or {}).get("last_score"),
                "reviews_passed": (meta.get("mastery") or {}).get("reviews_passed") or 0,
                "reviews_failed": (meta.get("mastery") or {}).get("reviews_failed") or 0,
                "weak_items": list(meta.get("weak_items") or []),
                "remedial": {
                    "active": bool(remedial.get("active")),
                    "due": remedial.get("due"),
                    "weak_items": list(remedial.get("weak_items") or []),
                    "origin_stage": remedial.get("origin_stage"),
                },
            }
        )

    if as_json:
        print(json.dumps({"today": today.isoformat(), "timezone": "Asia/Shanghai", "count": len(rows), "books": rows}, ensure_ascii=False, indent=2))
        return

    print(f"今天：{today.isoformat()}（Asia/Shanghai）")
    print(f"共 {len(rows)} 本书")
    if not rows:
        print("books/ 目录为空。用 --init 建档后再查看进度。")
        return
    print()
    for row in rows:
        status_map = {"reviewing": "复习中", "studying": "学习中", "completed": "已完成"}
        status_s = status_map.get(row["status"] or "", row["status"] or "未知")
        stage_s = stage_label(row["current_stage"] or "")
        next_s = row["next_review_date"] or "无"
        passed_stages = "、".join(f"第{s}天" for s in row["completed_stages"]) or "无"
        weak = "、".join(row["weak_items"]) or "无"
        last = row["last_score"]
        last_s = "无" if last is None else str(last)
        print(f"《{row['title']}》（{row['slug']}）")
        print(f"  作者：{row['author']}  来源：{row['source']}")
        print(f"  状态：{status_s}  当前阶段：{stage_s}  下次正规复习：{next_s}")
        print(f"  已通过阶段：{passed_stages}  掌握度：{row['mastery_percent']}%（{len(row['completed_stages'])}/4）")
        print(f"  最近得分：{last_s}  通过/未过：{row['reviews_passed']}/{row['reviews_failed']}")
        print(f"  薄弱点：{weak}")
        if row["remedial"]["active"]:
            origin = row["remedial"].get("origin_stage")
            extra = f"，针对第{origin}天" if origin else ""
            print(f"  回炉：{row['remedial']['due']}{extra}")
        print()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="读书私教间隔复习工具（时区 Asia/Shanghai）",
        epilog="默认动作是 --list。路径：/home/box/reading-tutor/books/",
    )
    parser.add_argument("--list", action="store_true", help="列出今天到期/已逾期的复习，以及未来 3 天预告（默认）")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出（配合 --list 或 --status）")
    parser.add_argument("--init", metavar="SLUG", help="为书籍建档并排 1/3/7/30 天复习")
    parser.add_argument("--title", help="书名（配合 --init）")
    parser.add_argument("--author", help="作者（配合 --init）")
    parser.add_argument("--source", help="来源说明（配合 --init）")
    parser.add_argument("--record-review", metavar="SLUG", help="记录一次复习成绩")
    parser.add_argument("--stage", choices=["1", "3", "7", "30", "remedial"], help="复习阶段")
    parser.add_argument("--score", type=int, help="得分 0–100")
    parser.add_argument("--weak", dest="weak", default=None, help="薄弱知识点，逗号分隔")
    parser.add_argument("--notes", default=None, help="简评")
    parser.add_argument("--postpone", metavar="SLUG", help="把下次复习顺延 N 天")
    parser.add_argument("--days", type=int, default=None, help="顺延天数，默认 1（配合 --postpone）")
    parser.add_argument("--status", action="store_true", help="列出所有已学/在学书籍及掌握度")
    return parser


def main(argv: list[str] | None = None) -> None:
    BOOKS_DIR.mkdir(parents=True, exist_ok=True)
    parser = build_parser()
    args = parser.parse_args(argv)

    actions = [bool(args.init), bool(args.record_review), bool(args.postpone), bool(args.status), bool(args.list)]
    # --json 单独出现时视为 --list --json
    if sum(1 for a in actions if a) > 1:
        die("请只使用一个动作：--list / --init / --record-review / --postpone / --status。")

    if args.init:
        cmd_init(args)
    elif args.record_review:
        if args.stage is None or args.score is None:
            die("--record-review 必须同时提供 --stage 和 --score。")
        cmd_record_review(args)
    elif args.postpone:
        if args.days is None:
            args.days = 1
        cmd_postpone(args)
    elif args.status:
        cmd_status(args.json)
    else:
        # 默认 --list；允许只传 --json
        cmd_list(args.json)


if __name__ == "__main__":
    main()
