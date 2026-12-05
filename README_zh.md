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
Link = "https://www.github.com/xxx/xxx.git（同上）"
License = "..."

[[Dependencies]]
Name = "someone/other-lib"
Version = ">=1.0.0, <2.0.0"
```
4. 将你的库推送到https://www.github.com/xxx/xxx.git
5. 发起PR

# 依赖（Dependencies）

字段名大小写不敏感；生成的 `lib.json` 使用小写。
`Dependencies` 为可选项。每一项通过 `<github用户名>/<库名>` 指向本仓库中的另一个库，
与 `libs/<github用户名>/<库名>/` 目录一一对应。

`Version` 支持用逗号分隔的多个约束：

| 约束 | 含义 |
| --- | --- |
| `*` | 任意版本 |
| `1.2.3` / `=1.2.3` | 精确等于 `1.2.3` |
| `>=1.0.0`、`>1.0.0`、`<=2.0.0`、`<2.0.0` | 版本比较 |
| `^1.2.3` | `>=1.2.3` 且 `<2.0.0`（`^0.2.3` 则为 `<0.3.0`） |
| `~1.2.3` | `>=1.2.3` 且 `<1.3.0` |

版本号可以带 `v` 前缀（例如 `v1.0.0`）。

# 校验规则

每个 PR 都会运行 [`.github/scripts/validate_libs.py`](.github/scripts/validate_libs.py)：

- 改动必须位于 `libs/<你的github用户名>/<库名>/` 内；
- 库目录必须包含 `LICENSE` 以及 `lib.toml` 或 `lib.json`；
- `Name`、`Author`、`Version`、`Description`、`Link`、`License` 为必填；
- 依赖必须存在于本仓库，不能依赖自身，且依赖关系不能成环；
- 依赖库的当前 `Version` 必须满足声明的版本约束；
- 两个文件同时存在时以 `lib.toml` 为准，`lib.json` 由机器人自动生成并提交。

校验通过的 PR 会被自动 squash 合并。