#!/usr/bin/env python3
"""Validate vortex-libs pull requests and keep lib.json in sync with lib.toml.

Rules enforced:
  * every change lives under libs/<pr-author>/<library>/
  * each library ships a LICENSE plus lib.toml or lib.json
  * required metadata fields are present and non-empty
  * dependencies reference libraries that exist in this repository
  * a library cannot depend on itself and the graph must stay acyclic
  * every dependency version constraint is satisfied by the target library
  * lib.json is regenerated from lib.toml (the canonical source) when needed
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

FIELDS = ("name", "author", "version", "description", "link", "license")
OUTPUT_FIELDS = (*FIELDS, "dependencies")
DEP_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
CONSTRAINT_RE = re.compile(
    r"^(>=|<=|==|!=|>|<|=|\^|~)?\s*[vV]?([0-9][0-9A-Za-z.+\-_]*)$"
)

errors: list[str] = []


def error(message: str) -> None:
    errors.append(message)
    print(f"::error::{message}")


def notice(message: str) -> None:
    print(f"::notice::{message}")


def parse_version(value: str) -> list[int]:
    text = str(value).strip().lstrip("vV")
    numbers: list[int] = []
    for part in re.split(r"[.+\-_]", text):
        match = re.match(r"^(\d+)", part)
        if not match:
            break
        numbers.append(int(match.group(1)))
    if not numbers:
        raise ValueError(f"invalid version '{value}'")
    return numbers


def compare_versions(left: str, right: str) -> int:
    a = parse_version(left)
    b = parse_version(right)
    length = max(len(a), len(b))
    a += [0] * (length - len(a))
    b += [0] * (length - len(b))
    return (a > b) - (a < b)


def bump(version: str, index: int) -> str:
    numbers = parse_version(version)
    numbers += [0] * (3 - len(numbers))
    numbers[index] += 1
    for position in range(index + 1, len(numbers)):
        numbers[position] = 0
    return ".".join(str(number) for number in numbers[:3])


def satisfies(version: str, constraint: str) -> bool:
    text = (constraint or "").strip()
    if text.lower() in ("", "*", "any", "latest"):
        return True
    for clause in text.split(","):
        clause = clause.strip()
        if not clause:
            continue
        match = CONSTRAINT_RE.match(clause)
        if not match:
            raise ValueError(f"invalid constraint '{clause}'")
        operator = match.group(1) or "="
        target = match.group(2)
        result = compare_versions(version, target)
        if operator in ("=", "==") and result != 0:
            return False
        if operator == "!=" and result == 0:
            return False
        if operator == ">" and result <= 0:
            return False
        if operator == ">=" and result < 0:
            return False
        if operator == "<" and result >= 0:
            return False
        if operator == "<=" and result > 0:
            return False
        if operator == "^":
            numbers = parse_version(target)
            if numbers[0] > 0:
                upper = bump(target, 0)
            elif len(numbers) > 1 and numbers[1] > 0:
                upper = bump(target, 1)
            else:
                upper = bump(target, 2)
            if result < 0 or compare_versions(version, upper) >= 0:
                return False
        if operator == "~":
            upper = bump(target, 1)
            if result < 0 or compare_versions(version, upper) >= 0:
                return False
    return True


def normalize_dependencies(raw: object, where: str) -> list[dict[str, str]]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        error(f"{where}: 'dependencies' must be an array of objects.")
        return []
    dependencies: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(raw):
        label = f"{where}: dependencies[{index}]"
        if not isinstance(item, dict):
            error(f"{label} must be an object with 'name' and 'version'.")
            continue
        fields = {str(key).lower(): value for key, value in item.items()}
        name = str(fields.get("name") or "").strip()
        version = str(fields.get("version") or "").strip() or "*"
        if not name:
            error(f"{label}: missing 'name'.")
            continue
        if not DEP_NAME_RE.match(name):
            error(f"{label}: '{name}' must look like '<github-username>/<library>'.")
            continue
        key = name.lower()
        if key in seen:
            error(f"{label}: duplicate dependency '{name}'.")
            continue
        try:
            satisfies("0.0.0", version)
        except ValueError as exc:
            error(f"{label}: {exc}")
            continue
        seen.add(key)
        dependencies.append({"name": name, "version": version})
    return dependencies


def read_metadata(path: Path, strict: bool) -> dict | None:
    try:
        content = path.read_text(encoding="utf-8")
        data = tomllib.loads(content) if path.suffix == ".toml" else json.loads(content)
    except Exception as exc:  # noqa: BLE001 - report any parser failure
        if strict:
            error(f"{path}: parse error ({exc}).")
        return None
    if not isinstance(data, dict):
        if strict:
            error(f"{path}: expected a table/object.")
        return None
    fields = {str(key).lower(): value for key, value in data.items()}
    metadata: dict = {}
    for field in FIELDS:
        value = fields.get(field)
        if value is None or str(value).strip() == "":
            if strict:
                error(f"{path}: missing/empty '{field}'.")
        else:
            metadata[field] = value
    if strict:
        metadata["dependencies"] = normalize_dependencies(
            fields.get("dependencies"), str(path)
        )
    else:
        metadata["dependencies"] = _lenient_dependencies(fields.get("dependencies"))
    return metadata


def _lenient_dependencies(raw: object) -> list[dict[str, str]]:
    dependencies: list[dict[str, str]] = []
    if not isinstance(raw, list):
        return dependencies
    for item in raw:
        if not isinstance(item, dict):
            continue
        fields = {str(key).lower(): value for key, value in item.items()}
        name = str(fields.get("name") or "").strip()
        if name and DEP_NAME_RE.match(name):
            dependencies.append(
                {"name": name, "version": str(fields.get("version") or "*")}
            )
    return dependencies


def last_commit_ts(path: Path) -> int:
    try:
        output = subprocess.check_output(
            ["git", "log", "-1", "--format=%ct", "--", str(path)],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        return int(output or 0)
    except (subprocess.CalledProcessError, ValueError):
        return 0


def changed_files() -> list[str]:
    base = os.environ["BASE_REF"]
    head = "HEAD" if os.environ.get("SAME_REPO") == "true" else os.environ["HEAD_SHA"]
    output = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", f"origin/{base}...{head}"],
        text=True,
    )
    return [line.strip() for line in output.splitlines() if line.strip()]


def build_catalog() -> dict[str, dict]:
    catalog: dict[str, dict] = {}
    root = Path("libs")
    if not root.is_dir():
        return catalog
    for owner_dir in sorted(path for path in root.iterdir() if path.is_dir()):
        for lib_dir in sorted(path for path in owner_dir.iterdir() if path.is_dir()):
            toml_path = lib_dir / "lib.toml"
            json_path = lib_dir / "lib.json"
            if toml_path.is_file() and json_path.is_file():
                source = (
                    toml_path
                    if last_commit_ts(toml_path) >= last_commit_ts(json_path)
                    else json_path
                )
            elif toml_path.is_file():
                source = toml_path
            elif json_path.is_file():
                source = json_path
            else:
                continue
            key = f"{owner_dir.name}/{lib_dir.name}".lower()
            catalog[key] = {"path": lib_dir, "meta": read_metadata(source, strict=False)}
    return catalog


def find_cycles(
    graph: dict[str, list[str]], skip_self: set[str] | frozenset[str] = frozenset()
) -> list[list[str]]:
    color = {node: 0 for node in graph}
    stack: list[str] = []
    cycles: list[list[str]] = []
    seen: set[frozenset[str]] = set()

    def visit(node: str) -> None:
        color[node] = 1
        stack.append(node)
        for neighbor in graph.get(node, []):
            if neighbor not in graph:
                continue
            if neighbor == node and node in skip_self:
                continue
            if color.get(neighbor, 0) == 0:
                visit(neighbor)
            elif color.get(neighbor) == 1:
                cycle = stack[stack.index(neighbor) :] + [neighbor]
                signature = frozenset(cycle)
                if signature not in seen:
                    seen.add(signature)
                    cycles.append(cycle)
        stack.pop()
        color[node] = 2

    for node in graph:
        if color.get(node, 0) == 0:
            visit(node)
    return cycles


def finish() -> int:
    if not errors:
        return 0
    err_file = os.environ.get("ERR_FILE")
    if err_file:
        Path(err_file).write_text("\n".join(errors) + "\n", encoding="utf-8")
    return 1


def main() -> int:
    author = os.environ["AUTHOR"]
    prefix = f"libs/{author}/".lower()
    files = changed_files()
    if not files:
        error("PR contains no changes.")
        return finish()

    changed_libs: set[str] = set()
    for file in files:
        if not file.lower().startswith(prefix):
            error(f"'{file}' is outside '{prefix}'.")
            continue
        parts = file[len(prefix) :].split("/")
        if len(parts) < 2:
            error(f"'{file}' must be under '{prefix}<library>/'.")
            continue
        changed_libs.add(f"{file[:len(prefix)]}{parts[0]}")

    catalog = build_catalog()
    current_meta: dict[str, dict] = {}
    pending_writes: list[tuple[Path, dict]] = []

    for library in sorted(changed_libs):
        path = Path(library)
        if not path.is_dir():
            continue
        if not any(entry.name.startswith("LICENSE") for entry in path.iterdir()):
            error(f"{library}: missing LICENSE.")
        toml_path = path / "lib.toml"
        json_path = path / "lib.json"
        has_toml = toml_path.is_file()
        has_json = json_path.is_file()
        if not has_toml and not has_json:
            error(f"{library}: missing lib.toml or lib.json.")
            continue
        toml_meta = read_metadata(toml_path, strict=True) if has_toml else None
        json_meta = read_metadata(json_path, strict=True) if has_json else None
        if has_toml and has_json:
            source = (
                toml_meta
                if last_commit_ts(toml_path) >= last_commit_ts(json_path)
                else json_meta
            )
        else:
            source = toml_meta or json_meta
        if source is None:
            continue
        try:
            library_key = "/".join(path.relative_to("libs").parts).lower()
        except ValueError:
            library_key = library.lower()
        current_meta[library_key] = source
        if has_toml and all(field in source for field in FIELDS):
            canonical = {field: source[field] for field in OUTPUT_FIELDS}
            if json_meta != canonical:
                pending_writes.append((json_path, canonical))

    all_meta = {
        key: entry["meta"]
        for key, entry in catalog.items()
        if entry.get("meta")
    }
    all_meta.update(current_meta)

    for library, metadata in all_meta.items():
        for dependency in metadata.get("dependencies", []):
            name = dependency["name"]
            target_key = name.lower()
            if target_key == library:
                error(f"{library}: cannot depend on itself ('{name}').")
                continue
            target = catalog.get(target_key)
            if not target or not target.get("meta"):
                error(f"{library}: dependency '{name}' was not found under libs/.")
                continue
            target_meta = current_meta.get(target_key) or target["meta"] or {}
            target_version = target_meta.get("version")
            if not target_version:
                error(f"{library}: dependency '{name}' has no version metadata.")
                continue
            try:
                compatible = satisfies(str(target_version), dependency["version"])
            except ValueError as exc:
                error(f"{library}: dependency '{name}': {exc}.")
                continue
            if not compatible:
                error(
                    f"{library}: dependency '{name}' version {target_version} "
                    f"does not satisfy '{dependency['version']}'."
                )

    graph: dict[str, list[str]] = {
        key: [dep["name"].lower() for dep in (entry.get("meta") or {}).get("dependencies", [])]
        for key, entry in catalog.items()
    }
    for key, metadata in current_meta.items():
        graph[key] = [
            dependency["name"].lower()
            for dependency in metadata.get("dependencies", [])
        ]
    for cycle in find_cycles(graph, set(current_meta)):
        error("dependency cycle detected: " + " -> ".join(cycle))

    if errors:
        return finish()

    for path, data in pending_writes:
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            continue
        path.write_text(text, encoding="utf-8")
        notice(f"Wrote {path}")

    return finish()


if __name__ == "__main__":
    sys.exit(main())
