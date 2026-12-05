# vortex-libs
![License](https://img.shields.io/github/license/i8donkey/vortex-libs) ![Author](https://img.shields.io/badge/Author-i8doney-orange)
> English version：[readme](README.md)

这是一个为[vortex](https://www.github.com/i8doney/vortex)服务的项目，主要的作用为存储vortex的第三方库。

# 如何使用
1. 访问[releases](https://github.com/I8donkey/Vortex/releases)获取最新版vortex
2. 运行命令`git clone https://www.github.com/i8donkey/vortex-libs`
3. 按照以下的格式创作你的库：
```
vortex-libs/
    ...
    libs/
        ...
        你的github用户名/
            ...
            你的库的名字/
                LICENSE
                lib.toml或者lib.json
```
lib.json:
```json
{
    "Name":...,
    "Author":...,
    "Version":...,
    "Description":"...",
    "Link":"https://www.github.com/xxx/xxx.git（也可以用其他的git平台）",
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
Link = "https://www.github.com/xxx/xxx.git（同上）"
License = "..."
Dependencies = [
    { Name = "owner/library", Version = ">=1.0.0" },
]
```
4. 将你的库推送到https://www.github.com/xxx/xxx.git
5. 发起PR

# 依赖
一个库可以依赖本仓库中的其他库。每个依赖是一个对象，包含 `Name`
（`<github用户名>/<库名>`）和 `Version` 版本约束。字段名大小写不敏感，
自动生成的 `lib.json` 使用小写字段名。

| 约束 | 含义 |
| --- | --- |
| `*` | 任意版本 |
| `=1.2.3` / `==1.2.3` | 精确等于 `1.2.3` |
| `>1.2.3`、`>=1.2.3`、`<1.2.3`、`<=1.2.3` | 比较 |
| `!=1.2.3` | 除 `1.2.3` 之外的版本 |
| `^1.2.3` | `>=1.2.3` 且 `<2.0.0`；`^0.2.3` → `<0.3.0`；`^0.0.3` → `<0.0.4` |
| `~1.2.3` | `>=1.2.3` 且 `<1.3.0` |

多条约束用逗号分隔表示 AND，例如 `">=1.0.0, <2.0.0"`；版本号允许带 `v` 前缀（`v1.2.3`）。

# 校验规则
每个 PR 都会自动校验：

- 改动必须位于 `libs/<你的github用户名>/<库名>/` 之下。
- 必须包含 `LICENSE` 以及 `lib.toml` 或 `lib.json`。
- 元数据字段（`name`、`author`、`version`、`description`、`link`、`license`）必填。
- 依赖必须存在于本仓库、不能依赖自身、必须满足版本约束，且不能形成循环依赖。
- 若以较新的 `lib.toml` 为源，会自动生成并提交 `lib.json`。
- 校验通过后 PR 会被自动 squash 合并。