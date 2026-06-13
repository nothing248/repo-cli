"""
Git 操作辅助模块

提供 Git 操作的封装函数，包括：
- 检查未提交的变更
- 创建提交
- 管理远程仓库
- 推送到远程
- 检查仓库状态
"""

import subprocess
from pathlib import Path


def run_git_command(
    repo_path: Path,
    command: list[str],
) -> tuple[bool, str, str]:
    """
    在指定仓库中运行 Git 命令。

    Args:
        repo_path: 仓库路径
        command: Git 子命令列表（不包含 ``git``）

    Returns:
        ``(是否成功, 标准输出, 标准错误)``
    """
    try:
        result = subprocess.run(
            ["git"] + command,
            cwd=repo_path,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        return result.returncode == 0, result.stdout.strip(), result.stderr.strip()

    except Exception as e:
        return False, "", str(e)


def is_git_repository(repo_path: Path) -> bool:
    """
    检查路径是否是 Git 仓库。

    Args:
        repo_path: 要检查的路径

    Returns:
        是否是 Git 仓库
    """
    git_dir = repo_path / ".git"
    return git_dir.exists() and git_dir.is_dir()


def get_remote_url(
    repo_path: Path, remote_name: str = "origin"
) -> str | None:
    """
    获取远程仓库 URL。

    Args:
        repo_path: 仓库路径
        remote_name: 远程名称

    Returns:
        远程 URL，如果不存在返回 None
    """
    success, stdout, _ = run_git_command(
        repo_path,
        ["remote", "get-url", remote_name],
    )

    if success and stdout:
        return stdout
    return None


def has_remote_by_domain(
    repo_path: Path,
    domain: str,
) -> tuple[bool, str | None, str | None]:
    """
    检查是否已配置指定域名的远程仓库。

    Args:
        repo_path: 仓库路径
        domain: 域名（如 gitee.com, github.com）

    Returns:
        ``(是否已配置, 远程URL, 远程名称)``
    """
    success, stdout, _ = run_git_command(repo_path, ["remote", "-v"])

    if not success:
        return False, None, None

    for line in stdout.split("\n"):
        if domain in line and "(push)" in line:
            parts = line.split()
            if len(parts) >= 2:
                remote_name = parts[0]
                remote_url = parts[1]
                return True, remote_url, remote_name

    return False, None, None


def has_gitee_remote(
    repo_path: Path,
) -> tuple[bool, str | None, str | None]:
    """
    检查是否已配置 Gitee 远程仓库。

    Args:
        repo_path: 仓库路径

    Returns:
        ``(是否已配置, 远程URL, 远程名称)``
    """
    return has_remote_by_domain(repo_path, "gitee.com")


def add_remote(
    repo_path: Path, remote_url: str, remote_name: str = "origin"
) -> tuple[bool, str]:
    """
    添加或更新远程仓库。

    如果远程已存在且 URL 不同，则更新 URL。

    Args:
        repo_path: 仓库路径
        remote_url: 远程仓库 URL
        remote_name: 远程名称

    Returns:
        ``(是否成功, 错误信息)``
    """
    existing_url = get_remote_url(repo_path, remote_name)

    if existing_url:
        if existing_url == remote_url:
            return True, ""
        else:
            success, _, stderr = run_git_command(
                repo_path,
                ["remote", "set-url", remote_name, remote_url],
            )
            return success, stderr
    else:
        success, _, stderr = run_git_command(
            repo_path,
            ["remote", "add", remote_name, remote_url],
        )
        return success, stderr


def remove_remote(
    repo_path: Path, remote_name: str
) -> tuple[bool, str]:
    """
    移除远程仓库。

    如果远程不存在则视为成功。

    Args:
        repo_path: 仓库路径
        remote_name: 远程名称

    Returns:
        ``(是否成功, 错误信息)``
    """
    existing_url = get_remote_url(repo_path, remote_name)

    if not existing_url:
        return True, ""

    success, _, stderr = run_git_command(
        repo_path,
        ["remote", "remove", remote_name],
    )
    return success, stderr


def has_uncommitted_changes(
    repo_path: Path,
) -> tuple[bool, list[str]]:
    """
    检查是否有未提交的变更。

    Args:
        repo_path: 仓库路径

    Returns:
        ``(是否有变更, 变更文件列表)``
    """
    success, stdout, _ = run_git_command(repo_path, ["status", "--porcelain"])

    if not success or not stdout:
        return False, []

    changed_files = [line.strip() for line in stdout.split("\n") if line.strip()]
    return True, changed_files


def commit_all_changes(
    repo_path: Path, message: str
) -> tuple[bool, str]:
    """
    添加并提交所有变更。

    Args:
        repo_path: 仓库路径
        message: 提交消息

    Returns:
        ``(是否成功, 错误信息)``
    """
    success, _, stderr = run_git_command(repo_path, ["add", "-A"])
    if not success:
        return False, f"添加文件失败: {stderr}"

    success, _, stderr = run_git_command(repo_path, ["commit", "-m", message])
    if not success:
        return False, f"提交失败: {stderr}"

    return True, ""


def push_to_remote(
    repo_path: Path,
    remote_name: str = "origin",
    branch: str | None = None,
    set_upstream: bool = True,
) -> tuple[bool, str]:
    """
    推送到远程仓库。

    Args:
        repo_path: 仓库路径
        remote_name: 远程名称
        branch: 分支名称，为 None 时自动检测当前分支
        set_upstream: 是否设置上游分支

    Returns:
        ``(是否成功, 错误信息)``
    """
    if branch is None:
        success, current_branch, _ = run_git_command(
            repo_path, ["branch", "--show-current"]
        )
        branch = current_branch if success and current_branch else "master"

    command = ["push"]
    if set_upstream:
        command.extend(["-u", remote_name, branch])
    else:
        command.extend([remote_name, branch])

    success, stdout, stderr = run_git_command(repo_path, command)

    if not success:
        return False, stderr or stdout

    return True, ""


def get_commit_count(repo_path: Path) -> int:
    """
    获取提交数量。

    Args:
        repo_path: 仓库路径

    Returns:
        提交数量
    """
    success, stdout, _ = run_git_command(
        repo_path,
        ["rev-list", "--count", "HEAD"],
    )

    if success and stdout.isdigit():
        return int(stdout)
    return 0


def get_current_branch(repo_path: Path) -> str | None:
    """
    获取当前分支名称。

    Args:
        repo_path: 仓库路径

    Returns:
        分支名称，如果获取失败返回 None
    """
    success, stdout, _ = run_git_command(repo_path, ["branch", "--show-current"])

    if success and stdout:
        return stdout
    return None


def init_git_repository(repo_path: Path) -> bool:
    """
    在指定路径初始化 Git 仓库。

    Args:
        repo_path: 要初始化的目录路径

    Returns:
        成功返回 True，失败返回 False
    """
    try:
        result = subprocess.run(
            ["git", "init"],
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
        )
        return True
    except subprocess.CalledProcessError:
        return False
    except FileNotFoundError:
        return False
