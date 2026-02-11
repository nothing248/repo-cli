# Git 仓库批量初始化工具

这是一个用于批量检查和初始化Git仓库的Python工具。该工具会遍历指定目录下的所有子目录，检查每个子目录是否是Git仓库，如果不是则自动初始化。

## 功能特性

✅ **自动检测** - 遍历目录下的所有一级子目录，自动识别Git仓库  
✅ **两级搜索** - 支持搜索两级子目录，智能跳过Git仓库的子目录  
✅ **智能初始化** - 对非Git仓库的子目录自动执行`git init`  
✅ **目录排除** - 支持排除特定子目录（如`.venv`、`node_modules`等）  
✅ **详细日志** - 实时显示每个子目录的处理状态  
✅ **统计报告** - 输出已存在、新创建和失败的仓库统计  
✅ **完整列表** - 最终显示所有Git仓库的完整路径列表  
✅ **错误处理** - 捕获并报告初始化失败的情况  

## 环境要求

### 必需环境

- **Python**: 3.7 或更高版本
- **Git**: 需要安装Git并添加到系统PATH环境变量

### 包管理工具

本项目使用 [UV](https://github.com/astral-sh/uv) 进行Python包管理。

## 安装步骤

### 1. 安装UV（如果尚未安装）

在Windows PowerShell中运行：

```powershell
# 使用pip安装UV
pip install uv
```

或者使用官方安装脚本：

```powershell
# 下载并执行安装脚本
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### 2. 安装Git（如果尚未安装）

从 [Git官网](https://git-scm.com/download/win) 下载并安装Git for Windows。

安装完成后，在PowerShell中验证：

```powershell
git --version
```

### 3. 克隆或下载本项目

```powershell
# 如果项目在Git仓库中
git clone <repository-url>
cd repo_sync

# 或直接进入项目目录
cd e:\projects\self\repo_sync
```

### 4. 创建虚拟环境（可选但推荐）

使用UV创建和管理虚拟环境：

```powershell
# UV会自动创建虚拟环境
uv venv
```

激活虚拟环境：

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1

# Windows CMD
.venv\Scripts\activate.bat
```

## 使用方法

### 基本用法

#### 方式1：命令行参数

直接在命令行中指定目标目录：

```powershell
# 使用UV运行（推荐）
uv run init_git_repos.py "E:\your\target\directory"

# 或使用Python直接运行
python init_git_repos.py "E:\your\target\directory"
```

#### 方式2：交互式输入

不带参数运行脚本，然后根据提示输入目录路径：

```powershell
# 使用UV运行
uv run init_git_repos.py

# 或使用Python直接运行
python init_git_repos.py
```

然后输入目标目录路径：

```text
请输入要处理的目录路径:
> E:\your\target\directory
```

### 高级功能：排除特定目录

#### 查看默认排除列表

```powershell
python init_git_repos.py --show-default-exclude
```

默认排除的目录包括：

- `.venv` - Python虚拟环境
- `venv` - Python虚拟环境
- `node_modules` - Node.js依赖
- `__pycache__` - Python缓存
- `.git` - Git仓库元数据
- `.idea` - JetBrains IDE配置
- `.vscode` - VS Code配置
- `build` - 构建输出
- `dist` - 分发包
- `.egg-info` - Python包信息

#### 使用默认排除列表

默认情况下，脚本会自动排除上述目录：

```powershell
# 自动排除默认列表中的目录
python init_git_repos.py "E:\projects"
```

#### 添加自定义排除目录

使用`-e`或`--exclude`参数添加额外的排除目录：

```powershell
# 除了默认排除列表，还排除 temp 和 cache 目录
python init_git_repos.py "E:\projects" -e temp cache

# 或使用长参数名
python init_git_repos.py "E:\projects" --exclude temp cache backup
```

#### 不使用默认排除列表

如果您想要处理所有子目录（包括`.venv`等），可以禁用默认排除列表：

```powershell
# 处理所有子目录，不排除任何目录
python init_git_repos.py "E:\projects" --no-default-exclude

# 禁用默认列表，但仍排除自定义目录
python init_git_repos.py "E:\projects" --no-default-exclude -e temp
```

### 完整参数说明

```text
usage: init_git_repos.py [-h] [-e DIR [DIR ...]] [--no-default-exclude] 
                         [--show-default-exclude] [directory]

位置参数:
  directory             要处理的目标目录路径

可选参数:
  -h, --help            显示帮助信息
  -e DIR [DIR ...], --exclude DIR [DIR ...]
                        要排除的目录名称（可指定多个）
  --no-default-exclude  不使用默认排除列表
  --show-default-exclude
                        显示默认排除列表并退出
```

## 使用示例

### 示例1：基本使用

假设您有以下目录结构：

```text
E:\projects\
├── project-a\           # 已经是Git仓库
│   └── .git\
├── project-b\           # 不是Git仓库
├── project-c\           # 不是Git仓库
├── .venv\               # 虚拟环境（应该被排除）
└── project-d\           # 已经是Git仓库
    └── .git\
```

运行脚本：

```powershell
uv run init_git_repos.py "E:\projects"
```

输出示例：

```text
开始处理目录: E:\projects
搜索深度: 2 级

排除目录: .egg-info, .git, .idea, .venv, .vscode, __pycache__, build, dist, node_modules, venv

================================================================================
[project-a]
  ℹ 已是Git仓库
  ⊳ 跳过子目录搜索

[project-b]
  → 不是Git仓库，开始初始化...
  ✓ 初始化成功: Initialized empty Git repository in E:/projects/project-b/.git/

[project-c]
  → 不是Git仓库，开始初始化...
  ✓ 初始化成功: Initialized empty Git repository in E:/projects/project-c/.git/

[project-d]
  ℹ 已是Git仓库
  ⊳ 跳过子目录搜索

================================================================================

处理完成！统计信息：

总计: 4 个处理的子目录
  - 已存在的Git仓库: 2 个
  - 新初始化的Git仓库: 2 个
  - 初始化失败: 0 个
  - 已排除: 1 个

================================================================================
已存在的Git仓库:
================================================================================
  E:\projects\project-a
  E:\projects\project-d

================================================================================
新初始化的Git仓库:
================================================================================
  E:\projects\project-b
  E:\projects\project-c

================================================================================
完整的Git仓库路径列表 (所有成功的仓库):
================================================================================
  E:\projects\project-a
  E:\projects\project-b
  E:\projects\project-c
  E:\projects\project-d
```

### 示例2：两级目录搜索

假设您有嵌套的目录结构：

```text
E:\workspace\
├── company-a\              # 不是Git仓库
│   ├── project-1\       # 二级目录，是Git仓库
│   │   └── .git\
│   └── project-2\       # 二级目录，不是Git仓库
├── company-b\              # 已经是Git仓库
│   ├── .git\
│   └── sub-project\     # 二级目录，但父目录是Git仓库，会被跳过
└── standalone\             # 不是Git仓库，无子目录
```

运行脚本：

```powershell
python init_git_repos.py "E:\workspace"
```

输出示例：

```text
开始处理目录: E:\workspace
搜索深度: 2 级

排除目录: .egg-info, .git, .idea, .venv, .vscode, __pycache__, build, dist, node_modules, venv

================================================================================
[company-a]
  → 不是Git仓库，检测到子目录...
  ⤷ 搜索子目录...
    [company-a\project-1]
      ℹ 已是Git仓库
      ⊳ 跳过子目录搜索

    [company-a\project-2]
      → 不是Git仓库，开始初始化...
      ✓ 初始化成功: Initialized empty Git repository in E:/workspace/company-a/project-2/.git/

  ⊳ 子目录已处理，跳过当前目录初始化

[company-b]
  ℹ 已是Git仓库
  ⊳ 跳过子目录搜索

[standalone]
  → 不是Git仓库，开始初始化...
  ✓ 初始化成功: Initialized empty Git repository in E:/workspace/standalone/.git/

================================================================================

处理完成！统计信息：

总计: 4 个处理的子目录
  - 已存在的Git仓库: 2 个
  - 新初始化的Git仓库: 2 个
  - 初始化失败: 0 个
```

**注意**：在这个示例中，`company-a` 目录本身**没有**被初始化为Git仓库，因为它有子目录需要处理。只有 `company-a\project-2` 和 `standalone` 被初始化。这样避免了创建嵌套的Git仓库。

## 脚本说明

### 核心功能

脚本包含以下主要函数：

- `is_git_repository(path)` - 检查目录是否为Git仓库
- `init_git_repository(path)` - 初始化Git仓库
- `process_directory(root_path, exclude_dirs, max_depth)` - 递归处理目录，最多搜索两级
- `print_summary()` - 打印统计摘要和完整列表

### 工作流程

1. 接收目标目录路径（命令行参数或交互式输入）
2. 递归遍历目标目录下的子目录（最多两级）
3. 对每个子目录：
   - 检查是否存在`.git`文件夹
   - 如果是Git仓库，记录到"已存在"列表，**并跳过其子目录**
   - 如果不是：
     - **先检查是否有子目录**
     - **如果有子目录，先处理子目录，不初始化当前目录**（避免嵌套仓库）
     - **如果没有子目录，执行`git init`并记录到"新初始化"列表**
   - 如果初始化失败，记录到"失败"列表
4. 输出统计信息和完整的仓库路径列表

## 注意事项

⚠️ **搜索深度与智能逻辑**

- 脚本默认搜索**两级**子目录
- **关键逻辑**：
  - 如果一级目录已是Git仓库 → 跳过其子目录（避免在仓库内部创建嵌套仓库）
  - 如果一级目录不是Git仓库：
    - **先检查是否有子目录**
    - **如有子目录** → 先处理子目录，**不初始化父目录**
    - **如无子目录** → 初始化当前目录
- 这样可以**避免创建不必要的嵌套Git仓库**

⚠️ **权限问题**

- 确保对目标目录及其子目录有读写权限
- 如果遇到权限错误，可能需要以管理员身份运行PowerShell

⚠️ **路径处理**

- 支持绝对路径和相对路径
- 路径中的引号会被自动移除
- 建议使用绝对路径以避免歧义

⚠️ **仅处理两级子目录**

- 脚本只处理目标目录的直接子目录（一级）和孙子目录（二级）
- 不会递归处理更深层级的嵌套目录

## 故障排除

### 问题1：找不到git命令

**错误信息：**
```text
✗ 错误: 未找到git命令，请确保已安装Git并添加到系统PATH
```

**解决方法：**

1. 确认已安装Git for Windows
2. 将Git添加到系统PATH环境变量
3. 重启PowerShell或命令提示符

### 问题2：权限被拒绝

**错误信息：**
```text
✗ 初始化失败: Permission denied
```

**解决方法：**

- 以管理员身份运行PowerShell
- 检查目录的访问权限

### 问题3：UV命令未找到

**错误信息：**
```text
uv: The term 'uv' is not recognized...
```

**解决方法：**

1. 安装UV：`pip install uv`
2. 或直接使用Python：`python init_git_repos.py`

## 依赖项

本脚本**仅使用Python标准库**，无需安装额外的第三方依赖包：

- `os` - 操作系统接口
- `subprocess` - 子进程管理
- `sys` - 系统参数和功能
- `pathlib` - 面向对象的文件系统路径

## 系统兼容性

- ✅ **Windows 10/11** - 完全支持
- ✅ **Python 3.7+** - 推荐使用3.9或更高版本
- ✅ **PowerShell / CMD** - 两者均可使用

## 项目结构

```text
repo_sync/
├── init_git_repos.py      # 主脚本
├── README.md              # 本文档
└── prompts/               # 提示文档（可选）
    ├── 仓库创建.md
    └── 同步仓库.md
```

## 许可证

本项目代码可自由使用和修改。

## 贡献

欢迎提交问题报告和改进建议！

---

**最后更新**: 2026-02-11
