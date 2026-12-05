# vortex-libs
![License](https://img.shields.io/github/license/i8donkey/vortex-libs) ![Author](https://img.shields.io/badge/Author-i8doney-orange)
> 简体中文版见：[中文文档](README_zh.md)

This repository supports [vortex](https://www.github.com/i8doney/vortex) by hosting its third-party libraries.

# How to use
1. Go to [releases](https://github.com/I8donkey/Vortex/releases) and download the latest version of vortex.
2. Run `git clone https://www.github.com/i8donkey/vortex-libs`
3. Add your library using the following layout:
```
vortex-libs/
    ...
    libs/
        ...
        your-github-username/
            ...
            your-library-name/
                LICENSE
                lib.toml or lib.json
```
lib.json:
```json
{
    "Name":...,
    "Author":...,
    "Version":...,
    "Description":"...",
    "Link":"https://www.github.com/xxx/xxx.git (other Git platforms are also supported)",
    "License":...,
    "Dependencies":[
        {"Name":"owner/library","Version":">=1.0.0"}
    ]
}
```
lib.toml:
```toml
Name = "..."
Author = "..."
Version = "..."
Description = "..."
Link = "https://www.github.com/xxx/xxx.git (same as above)"
License = "..."
Dependencies = [
    { Name = "owner/library", Version = ">=1.0.0" },
]
```
4. push your lib to https://www.github.com/xxx/xxx.git
5. Open a pull request.

# Dependencies
A library can depend on other libraries in this repository. Each dependency is an
object with a `Name` (`<github-username>/<library>`) and a `Version` constraint.
Field names are case-insensitive, and the generated `lib.json` uses lowercase keys.

| Constraint | Meaning |
| --- | --- |
| `*` | any version |
| `=1.2.3` / `==1.2.3` | exactly `1.2.3` |
| `>1.2.3`, `>=1.2.3`, `<1.2.3`, `<=1.2.3` | comparison |
| `!=1.2.3` | any version except `1.2.3` |
| `^1.2.3` | `>=1.2.3` and `<2.0.0`; `^0.2.3` → `<0.3.0`; `^0.0.3` → `<0.0.4` |
| `~1.2.3` | `>=1.2.3` and `<1.3.0` |

Comma-separated constraints are combined with AND, e.g. `">=1.0.0, <2.0.0"`.
A `v` prefix (`v1.2.3`) is accepted.

# Validation
Every pull request is validated automatically:

- Changes must be inside `libs/<your-github-username>/<library>/`.
- A `LICENSE` file and `lib.toml` or `lib.json` are required.
- All metadata fields (`name`, `author`, `version`, `description`, `link`, `license`) are required.
- Dependencies must exist in this repository, must not point to the library itself,
  must satisfy their version constraints, and must not form a cycle.
- If `lib.toml` is the newer source, `lib.json` is generated and committed automatically.
- When validation passes the pull request is squash-merged automatically.