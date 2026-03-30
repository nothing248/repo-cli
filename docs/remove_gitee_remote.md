# 批量移除 Gitee 远程关联工具

这是一个用于批量解除本地 Git 仓库与 Gitee 之间远程关联（Remote）的 Python 辅助脚本。主要用于在同步失败（如报错 403 权限问题）、远程仓库地址变更，或需要重新绑定远程仓库时，快速清理遗留的 Gitee 配置。

## ✨ 功能特性

- 🗑️ **精准解除**: 只针对指向 `gitee.com` 的远程仓库（Remote）进行移除，不影响其他远程配置（如 GitHub、GitLab 等）。
- 🚀 **批量处理**: 支持通过文本文件（如 `directories.txt`）一次性对多个仓库进行批量脱绑。
- 🧪 **安全预览 (Dry Run)**: 提供空运行模式，提前预览哪些仓库会被处理，而不实际触发改动。
- 🎨 **清晰反馈**: 使用 Rich 库在终端中高亮显示处理状态、成功列表及错误原因。
- 🧩 **无缝集成**: 与本项目中的 `init_git_repos.py` 及 `sync_to_gitee.py` 的工作流和参数风格保持完全一致。

## 📋 前置要求

- **Python**: 3.7+ 
- **Git**: 命令行可用
- **包管理**: 已安装 `uv` 等工具（并包含 `rich` 等库，可通过 `uv sync` 安装依赖）

## 🚀 使用方法

### 方式 1：安全预览（强烈推荐首次使用）

使用 `--dry-run` 参数，脚本只会打印它将要接触哪些仓库以及找到的 Remote 信息，**不会**真正移除它们。

```powershell
uv run python remove_gitee_remote.py --from-file directories.txt --dry-run
```

### 方式 2：批量移除（通过文件）

如果明确需要执行移除，请运行以下命令。脚本将读取 `directories.txt` 中的路径列表，逐个移除 `gitee.com` 对应的远程仓库绑定。

```powershell
uv run python remove_gitee_remote.py --from-file directories.txt
```

### 方式 3：处理指定的一个或多个目录

您可以直接在命令行后追加目标仓库的路径。

```powershell
uv run python remove_gitee_remote.py "E:\projects\web\RuoYi-Vue" "E:\projects\web\another-project"
```

## 📝 命令行参数

```text
usage: remove_gitee_remote.py [-h] [-f FILE] [--dry-run] [directories ...]

批量移除本地Git仓库的Gitee关联

positional arguments:
  directories           要处理的仓库目录路径

optional arguments:
  -h, --help            显示帮助信息
  -f FILE, --from-file FILE
                        从文件读取目录列表（每行一个路径）
  --dry-run             空运行模式，不实际执行操作
```

## 🔄 典型故障排除工作流

当您在使用 `sync_to_gitee.py` 进行全量同步时，部分仓库可能会因为权限、URL 格式旧等原因产生报错。常见的处理流程如下：

1. **查阅报错**：发现类似 `Access denied` 或 `error: 403`，例如某仓库无法 Push。
2. **定位仓库**：将出错的仓库路径整理或确认。
3. **解除关联**：使用本工具将其 Gitee 远程记录清除。
   ```powershell
   uv run python remove_gitee_remote.py "E:\projects\web\RuoYi-Vue"
   ```
4. **验证修复**：调整 `.env` 凭证或确保 Gitee 上您对此仓库拥有写权限。
5. **重新同步**：再次运行 `sync_to_gitee.py`，工具将会把该仓库视作“未关联”，并尝试重新关联正确的 Gitee 地址并主动推送到云端。

## 📦 依赖

依赖项已统一存放于项目根目录的配置文件中，相关核心基础模块包括：
- `git_operations.py`: 用于底层 Git 命令交互。
- `rich`: 提供优美的终端输出格式。
