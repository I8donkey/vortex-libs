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
    "Dependencies": [
        { "Name": "someone/other-lib", "Version": ">=1.0.0, <2.0.0" }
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

[[Dependencies]]
Name = "someone/other-lib"
Version = ">=1.0.0, <2.0.0"
```
4. push your lib to https://www.github.com/xxx/xxx.git
5. Open a pull request.

# Dependencies

Key names are case-insensitive; the generated `lib.json` uses lowercase.
`Dependencies` is optional. Each entry points to another library in this
repository through `<github-username>/<library>`, matching its
`libs/<github-username>/<library>/` directory.

`Version` accepts one or more comma-separated constraints:

| Constraint | Meaning |
| --- | --- |
| `*` | any version |
| `1.2.3` / `=1.2.3` | exactly `1.2.3` |
| `>=1.0.0`, `>1.0.0`, `<=2.0.0`, `<2.0.0` | comparisons |
| `^1.2.3` | `>=1.2.3` and `<2.0.0` (`<0.3.0` for `^0.2.3`) |
| `~1.2.3` | `>=1.2.3` and `<1.3.0` |

Versions may be prefixed with `v` (for example `v1.0.0`).

# Validation

Every pull request runs [`.github/scripts/validate_libs.py`](.github/scripts/validate_libs.py):

- changes must stay inside `libs/<your-github-username>/<library>/`;
- the library must include `LICENSE` and `lib.toml` or `lib.json`;
- `Name`, `Author`, `Version`, `Description`, `Link` and `License` are required;
- dependencies must exist in this repository, cannot point to the library itself,
  and must not form a cycle;
- each dependency's current `Version` must satisfy the declared constraint;
- when both files exist, `lib.toml` is the source of truth and `lib.json` is
  regenerated and committed by the bot.

Pull requests that pass are squash-merged automatically.