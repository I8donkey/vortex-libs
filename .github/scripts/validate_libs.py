#!/usr/bin/env python3
"""校验 vortex-libs 的 PR 改动。

规则：
  * 改动必须位于 libs/<PR 作者>/<库名>/ 之下
  * 每个库必须包含 LICENSE 以及 lib.toml 或 lib.json
  * 元数据必须包含 name/author/version/description/link/license
  * dependencies 只能引用仓库中已存在的库，且版本需满足约束
  * 依赖图不允许出现环
  * 以 lib.toml 为源时会自动同步生成 lib.json
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath

FIELDS = ("name", "author", "version", "description", "link", "license")
OUTPUT_FIELDS = (*FIELDS, "dependencies")
DEP_KEYS = ("name", "version")
# 依赖标识：<github-username>/<library>
DEP_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
# 形如 >=1.2.0、^1.2.3、~1.2、v1.0.0、*
CONSTRAINT_ATOM_RE = re.compile(r"^(>=|<=|==|!=|>|<|=|\^|~)?\s*[vV]?([0-9][0-9A-Za-z.+\-_]*)$")
VERSION_RE = re.compile(r"^[vV]?([0-9][0-9A-Za-z.+\-_]*)$")

errors: list[str] = []


def error(message: str) -> None:
    errors.append(message)
    print(f"::error::{message}")


def rel(path: Path) -> str:
    return Path(path).as_posix()


def parse_version(text: str) -> list[int]:
    """把版本号解析成数字段，忽略 v 前缀与 -/+ 之后的内容。"""
    match = VERSION_RE.match(str(text).strip())
    if not match:
        raise ValueError(f"invalid version '{text}'")
    core = re.split(r"[-+]", match.group(1), maxsplit=1)[0]
    parts: list[int] = []
    for chunk in core.split("."):
        number = re.match(r"\d+", chunk)
        if not number:
            raise ValueError(f"invalid version '{text}'")
        parts.append(int(number.group()))
    return parts


def compare_versions(left: list[int], right: list[int]) -> int:
    a, b = list(left), list(right)
    size = max(len(a), len(b))
    a += [0] * (size - len(a))
    b += [0] * (size - len(b))
    for x, y in zip(a, b):
        if x != y:
            return -1 if x < y else 1
    return 0


def bump(parts: list[int], index: int) -> list[int]:
    """返回把指定段加一、其后归零的版本上界。"""
    index = min(index, len(parts) - 1)
    return parts[:index] + [parts[index] + 1]


def satisfies(version: str, constraint: str) -> bool:
    """判断版本是否满足约束；支持逗号分隔的多条 AND 约束。"""
    current = parse_version(version)
    text = str(constraint).strip()
    if not text or text == "*":
        return True
    for atom in text.split(","):
        atom = atom.strip()
        if not atom:
            continue
        match = CONSTRAINT_ATOM_RE.match(atom)
        if not match:
            raise ValueError(f"invalid version constraint '{constraint}'")
        operator = match.group(1) or "="
        target = parse_version(match.group(2))
        order = compare_versions(current, target)
        if operator in ("=", "=="):
            if order != 0:
                return False
        elif operator == "!=":
            if order == 0:
                return False
        elif operator == ">":
            if order <= 0:
                return False
        elif operator == ">=":
            if order < 0:
                return False
        elif operator == "<":
            if order >= 0:
                return False
        elif operator == "<=":
            if order > 0:
                return False
        elif operator == "^":
            if order < 0:
                return False
            if target[0] > 0:
                upper = bump(target, 0)
            elif len(target) > 1 and target[1] > 0:
                upper = bump(target, 1)
            elif len(target) > 2 and target[2] > 0:
                upper = bump(target, 2)
            else:
                upper = bump(target, len(target) - 1)
            if compare_versions(current, upper) >= 0:
                return False
        elif operator == "~":
            if order < 0:
                return False
            if compare_versions(current, bump(target, 1)) >= 0:
                return False
    return True


def normalize_dependencies(raw, where: str, strict: bool) -> list[dict]:
    """把 dependencies 统一成 [{"name": ..., "version": ...}]。"""
    if raw is None:
        return []
    if not isinstance(raw, list):
        if strict:
            error(f"{where}: 'dependencies' must be an array")
        return []
    result: list[dict] = []
    seen: set[str] = set()
    for index, item in enumerate(raw):
        label = f"{where}: dependencies[{index}]"
        if isinstance(item, str):
            name, _, constraint = item.partition(" ")
            item = {"name": name, "version": constraint or "*"}
        if not isinstance(item, dict):
            if strict:
                error(f"{label} must be an object or a string")
            continue
        unknown = sorted(str(key) for key in item if str(key).lower() not in DEP_KEYS)
        if unknown and strict:
            error(f"{label} has unknown field(s): {', '.join(unknown)}")
        lowered = {str(key).lower(): value for key, value in item.items()}
        name = str(lowered.get("name", "")).strip()
        if not DEP_NAME_RE.match(name):
            if strict:
                error(f"{label}.name must look like '<owner>/<library>', got '{name}'")
            continue
        constraint = str(lowered.get("version") or "*").strip()
        try:
            satisfies("0.0.0", constraint)  # 只检查约束语法
        except ValueError as exc:
            if strict:
                error(f"{label}.version: {exc}")
            continue
        key = name.lower()
        if key in seen:
            if strict:
                error(f"{label} duplicates dependency '{name}'")
            continue
        seen.add(key)
        result.append({"name": key, "version": constraint})
    return result


def read_metadata(path: Path, strict: bool) -> dict | None:
    """读取 lib.toml / lib.json，字段名大小写不敏感。"""
    try:
        if path.suffix == ".toml":
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        if strict:
            error(f"{rel(path)}: cannot parse ({exc})")
        return None
    if not isinstance(data, dict):
        if strict:
            error(f"{rel(path)}: top level must be an object")
        return None
    lowered = {str(key).lower(): value for key, value in data.items()}
    meta: dict = {}
    for field in FIELDS:
        value = lowered.get(field)
        if value is None or not str(value).strip():
            if strict:
                error(f"{rel(path)}: missing or empty field '{field}'")
            continue
        meta[field] = str(value).strip()
    meta["dependencies"] = normalize_dependencies(
        lowered.get("dependencies"), rel(path), strict
    )
    return meta


def output_view(meta: dict) -> dict:
    return {field: meta.get(field) for field in OUTPUT_FIELDS}


def last_commit_ts(path: str) -> int:
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", path],
            capture_output=True,
            text=True,
            check=True,
        )
        return int(result.stdout.strip() or 0)
    except Exception:
        return 0


def changed_files(base_ref: str, head: str) -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"origin/{base_ref}...{head}"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        error(f"cannot compute changed files: {result.stderr.strip()}")
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def build_catalog() -> dict[str, dict]:
    """扫描 libs/ 下所有库，构建 <owner>/<lib> -> 元数据 的目录。"""
    catalog: dict[str, dict] = {}
    root = Path("libs")
    if not root.is_dir():
        return catalog
    for owner_dir in sorted(root.iterdir()):
        if not owner_dir.is_dir():
            continue
        for lib_dir in sorted(owner_dir.iterdir()):
            if not lib_dir.is_dir():
                continue
            toml_path, json_path = lib_dir / "lib.toml", lib_dir / "lib.json"
            meta = None
            if json_path.is_file():
                meta = read_metadata(json_path, strict=False)
            if toml_path.is_file():
                toml_meta = read_metadata(toml_path, strict=False)
                if toml_meta and last_commit_ts(rel(toml_path)) >= last_commit_ts(rel(json_path)):
                    meta = toml_meta
            key = "/".join(lib_dir.relative_to(root).parts).lower()
            catalog[key] = {"path": lib_dir, "meta": meta}
    return catalog


def find_cycles(graph: dict[str, list[str]]) -> list[list[str]]:
    """DFS 三色标记检测有向图中的环。"""
    white, gray, black = 0, 1, 2
    color = {node: white for node in graph}
    stack: list[str] = []
    cycles: list[list[str]] = []

    def visit(node: str) -> None:
        color[node] = gray
        stack.append(node)
        for neighbor in graph.get(node, ()):
            if neighbor not in color:
                continue
            if color[neighbor] == gray:
                start = stack.index(neighbor)
                cycles.append(stack[start:] + [neighbor])
            elif color[neighbor] == white:
                visit(neighbor)
        stack.pop()
        color[node] = black

    for node in list(graph):
        if color[node] == white:
            visit(node)
    return cycles


def finish() -> None:
    if not errors:
        return
    err_file = os.environ.get("ERR_FILE")
    if err_file:
        Path(err_file).write_text("\n".join(errors), encoding="utf-8")
    print(f"::error::{len(errors)} validation error(s) found")
    sys.exit(1)


def main() -> None:
    author = os.environ.get("AUTHOR", "").strip()
    base_ref = os.environ.get("BASE_REF", "main").strip() or "main"

    if not author:
        error("missing AUTHOR environment variable")

    files = changed_files(base_ref, "HEAD")
    if not files:
        error("this pull request contains no changes")

    prefix = f"libs/{author.lower()}/"
    changed_dirs: list[Path] = []
    for name in files:
        if not name.lower().startswith(prefix):
            error(f"'{name}' is outside '{prefix}'")
            continue
        parts = PurePosixPath(name).parts
        if len(parts) < 4:
            error(f"'{name}' must be under '{prefix}<library>/'")
            continue
        lib_dir = Path(*parts[:3])
        if lib_dir not in changed_dirs:
            changed_dirs.append(lib_dir)

    current: dict[str, dict] = {}
    pending_writes: list[tuple[Path, dict]] = []

    for lib_dir in changed_dirs:
        if not lib_dir.is_dir():
            error(f"{rel(lib_dir)}: directory does not exist (deleting libraries is not allowed)")
            continue
        if not any(entry.upper().startswith("LICENSE") for entry in os.listdir(lib_dir)):
            error(f"{rel(lib_dir)}: missing LICENSE")
        toml_path, json_path = lib_dir / "lib.toml", lib_dir / "lib.json"
        has_toml, has_json = toml_path.is_file(), json_path.is_file()
        if not has_toml and not has_json:
            error(f"{rel(lib_dir)}: missing lib.toml or lib.json")
            continue
        toml_meta = read_metadata(toml_path, strict=True) if has_toml else None
        json_meta = read_metadata(json_path, strict=True) if has_json else None
        if toml_meta and json_meta:
            source = (
                toml_meta
                if last_commit_ts(rel(toml_path)) >= last_commit_ts(rel(json_path))
                else json_meta
            )
        else:
            source = toml_meta or json_meta
        if not source:
            continue
        key = "/".join(lib_dir.relative_to("libs").parts).lower()
        current[key] = source
        if source is not json_meta:
            if json_meta is None or output_view(json_meta) != output_view(source):
                pending_writes.append((json_path, source))

    # 仓库全量依赖校验：已存在的库 + 本次改动的库
    catalog = build_catalog()
    all_meta = {key: entry["meta"] for key, entry in catalog.items() if entry.get("meta")}
    all_meta.update(current)

    graph: dict[str, list[str]] = {key: [] for key in all_meta}
    for library in sorted(all_meta):
        for dependency in all_meta[library].get("dependencies", []):
            name = dependency["name"]
            if name == library:
                error(f"{library}: cannot depend on itself ('{name}')")
                continue
            if name not in all_meta:
                error(f"{library}: dependency '{name}' does not exist in this repository")
                continue
            graph[library].append(name)
            available = all_meta[name].get("version", "")
            try:
                if not satisfies(available, dependency["version"]):
                    error(
                        f"{library}: dependency '{name}' requires '{dependency['version']}', "
                        f"but repository has '{available}'"
                    )
            except ValueError as exc:
                error(f"{library}: dependency '{name}': {exc}")

    for cycle in find_cycles(graph):
        error("circular dependency detected: " + " -> ".join(cycle))

    finish()

    for path, meta in pending_writes:
        path.write_text(
            json.dumps(output_view(meta), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"::notice::Wrote {rel(path)}")


if __name__ == "__main__":
    main()
