# Codex / Antigravity 双引擎工程协作

## 目的和边界

Codex 负责集成分支、架构、代码审查和验收。Antigravity 可作为独立工程执行环境，在人工授权、GitHub 连接和额度满足后接手独立模块。本仓库提供任务清单、固定版本的交接命令和本地差异范围校验；不包含 Google API 调用，不会自动创建远程 Agent、调用付费模型或合并 PR。无需为此模块新增 API 密钥。

现有主分支 `main` 保持不变，集成分支为 `upgrade/newsroom-os-3-astra`（PR #8）。普通阶段进度记录在仓库，不重复发通知。由集成负责人核实远程权限、任务基准 SHA 和 CI 后再接受变更。

## 并行任务

| 任务 ID | 执行引擎 | 交付 |
|---|---|---|
| land-review-resolution | Codex | 土地人工复核决策及审计 |
| exchange-disclosures | Antigravity | 交易所公告连接器 |
| policy-monitor | Antigravity | 政策公告连接器 |
| reits-monitor | Antigravity | REITs 披露连接器 |

具体工作范围、验收条件和必需测试文件在 `config/engineering-handoff.json`。每个任务的路径范围互不重叠。公共工具网关、依赖和配置的变更由集成负责人单独安排；独立任务不得自行修改共享文件。如需新增路径，先提交清单修改到集成分支，再发出固定于新 SHA 的任务。不能以本地修改清单的方式绕过范围校验。

## 使用流程

在有 Git 与 Python 3.9+ 的可信本地或云端工作区，检出集成分支、用现有安装流程 `python -m pip install -e .` 安装，并取得真实基准：

```bash
git fetch origin upgrade/newsroom-os-3-astra
git switch upgrade/newsroom-os-3-astra
git merge --ff-only origin/upgrade/newsroom-os-3-astra
BASE=$(git rev-parse HEAD)
codex engineering-handoff plan \
  --task exchange-disclosures --base-sha "$BASE"
```

将 JSON 任务书交给指定执行引擎。Antigravity 的实际连接和启动由具备账户权限的人员在其官方界面操作；参见 [移动端文档](https://antigravity.google/docs/mobile/overview/)。选择现有 GitHub 仓库和指定基准，不要直接提交到集成或主分支。执行者从基准创建独立分支，例如：

```bash
git switch -c eng/antigravity/exchange-disclosures "$BASE"
# 编写该任务的代码、离线测试和文档；运行任务书中的测试命令。
# 只暂存任务范围内的文件，提交后检查工作区干净。
codex engineering-handoff check \
  --task exchange-disclosures --base-sha "$BASE"
```

检查从固定基准读取原始任务清单，验证当前分支、基准祖先关系、干净工作区、提交差异范围和必要文件，拒绝删除、符号链接及子模块等交付物。输出包括 base/head SHA、变更文件及明确未验证的测试、CI 和集成批准标志。它只检查净差异、不会检查提交历史中的内容，不能用于密钥扫描、权限验证或替代代码审查；工具本身也不能阻止未经批准的推送。

执行者推送其独立分支、创建指向集成分支的 PR，并附上基准 SHA、任务 ID、范围检查结果、实际测试命令和结果、已知限制。集成负责人使用独立可信的清单和工具重新检查 PR 的基准、提交和差异，检查 CI 状态，进行安全/数据来源/证据审核，再决定是否接收。当前 GitHub 两项 CI 的通过不代表真实数据源或模型接口已验证。集成分支更新后需检查冲突；必要时重新发出基准并测试，不能强制覆盖其他人的提交。

## 数据与安全

只允许公开官方资料或合成测试数据进入远程执行环境。新闻采访原件、未公开资料、本地数据库、访问令牌和密钥均不得上传。遵循现有工具网关、SSRF、资源上限、人工终审和发布权限约束。任何生产部署、外部发布、付费资源或新增账户授权须另行确认。

## 验证工具

```bash
PYTHONPATH=src python -m unittest discover -s tests -p test_engineering_handoff.py -v
```

当前代码提供工程协作前置工具，尚未验证 Antigravity 账户、额度、远程 Agent 或跨平台真实协作。上述四个业务任务为待执行分工，不视为已完成。

内置 `codex engineering-handoff` 入口与原独立模块命令使用相同实现。土地复核决策的本地实现已在集成分支交付；其真实业务验收及其他三个连接器任务仍待执行。任务清单保留作为范围和验收依据，不应将已完成的本地功能反复重建。
