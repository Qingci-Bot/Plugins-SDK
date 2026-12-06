# 编码规范与发版流程

## 1. 核心原则

- **零运行时依赖**：`pyproject.toml` 的 `dependencies` 必须保持为空，仅使用 Python 3.10+ 标准库；
- **向后兼容**：`1.x` 区间内不得破坏 `Qingci-Bot-CE` 的 `bot/plugin/abi.py` 符号契约；
- **单一事实来源**：版本号仅在 `qingci_plugin_sdk/__init__.py` 的 `__version__` 维护，`pyproject.toml` 动态读取。

---

## 2. 类型、命名与许可证头

- 所有源码文件（`qingci_plugin_sdk/`、`tests/`、`plugins/`、`scripts/`）必须带标准版权与 `SPDX-License-Identifier: GPL-3.0-or-later` 声明，提交前运行 `uv run python scripts/license_headers.py --check`；
- 面向公开 API 的函数与方法必须带完整类型注解（控制流必抛异常的方法标注 `NoReturn`）；
- Logger 命名统一使用 `qingci-bot.*` 前缀（如 `qingci-bot.sdk.llm_tool`、`qingci-bot.sdk.media`），便于宿主统一过滤。

---

## 3. 提交前本地门禁

```bash
# 1. 代码风格与格式化（与 CI 完全一致）
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .

# 2. 静态类型检查（含插件模板）
uv run --no-sync mypy qingci_plugin_sdk plugins/_template

# 3. 单元测试 + 分支覆盖率门禁（>= 90%）+ 文档一致性测试
uv run --no-sync pytest -q --cov --cov-report=term-missing --cov-fail-under=90

# 4. 版权/SPDX 头校验
uv run --no-sync python scripts/license_headers.py --check
```

---

## 4. 发版流程（PyPI Trusted Publishing）

本仓库以 **官方 PyPI** 为唯一分发渠道（不再使用 GitHub Releases），由 `.github/workflows/release.yml` 在推送 `v*` tag 后全自动校验、测试、构建 wheel 并经 OIDC Trusted Publishing 上传 PyPI：

1. 在分支上修改 `qingci_plugin_sdk/__init__.py` 的 `__version__`；
2. 运行 `uv lock --default-index https://pypi.org/simple`（严禁把镜像源写入 `uv.lock`）；
3. 在 `CHANGELOG.md` 顶部补充 `## [<version>] - YYYY-MM-DD` 段落（格式须严格匹配 `^## \[$ver\]`）；
4. 跑通上方全部本地门禁，提交 PR 并待 CI 全绿后合入 `main`；
5. 切回 `main` 拉取最新提交，打 annotated tag 并推送：

```bash
git checkout main && git pull --ff-only origin main
git tag -a v1.16.0 -m "Release v1.16.0"
git push origin v1.16.0
```
