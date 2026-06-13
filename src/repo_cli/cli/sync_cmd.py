"""
sync 子命令 - 同步本地 Git 仓库到 Gitee

对应原 sync_to_gitee.py 的全部功能。
"""

import os
from typing import Optional
from pathlib import Path

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

from repo_cli.core.config import load_config
from repo_cli.core.gitee import GiteeAPIClient
from repo_cli.core.platform import PlatformClient
from repo_cli.core.git import (
    add_remote,
    commit_all_changes,
    get_commit_count,
    get_current_branch,
    has_gitee_remote,
    has_uncommitted_changes,
    is_git_repository,
    push_to_remote,
)
from repo_cli.utils import resolve_directories

console = Console()


class SyncResult:
    """同步结果"""

    def __init__(self, repo_path: Path):
        self.repo_path = repo_path
        self.success = False
        self.skipped = False
        self.error_message = ""
        self.steps_completed: list[str] = []
        self.gitee_url = ""


def get_repo_name_from_path(repo_path: Path, config: dict) -> str:
    """
    从路径获取仓库名称。

    Args:
        repo_path: 仓库路径
        config: 配置字典

    Returns:
        仓库名称（可能包含后缀）
    """
    base_name = repo_path.name
    name_suffix = config.get("sync", {}).get("name_suffix", "")

    if name_suffix:
        return f"{base_name}{name_suffix}"
    return base_name


def sync_repository(
    repo_path: Path,
    gitee_client: PlatformClient,
    config: dict,
    dry_run: bool = False,
) -> SyncResult:
    """
    同步单个仓库到 Gitee。

    执行 7 步工作流：
    1. 检查 Git 仓库
    2. 检查提交数
    3. 检查 Gitee 远程
    4. 检查/创建 Gitee 仓库
    5. 关联远程
    6. 自动提交未提交变更
    7. 推送到 Gitee

    Args:
        repo_path: 仓库路径
        gitee_client: Gitee API 客户端
        config: 配置字典
        dry_run: 是否为空运行

    Returns:
        同步结果
    """
    result = SyncResult(repo_path)
    repo_name = get_repo_name_from_path(repo_path, config)

    console.print(f"\n[bold cyan]处理仓库: {repo_name}[/bold cyan]")
    console.print(f"路径: {repo_path}")

    # 步骤1: 检查是否是 Git 仓库
    if not is_git_repository(repo_path):
        result.error_message = "不是Git仓库"
        console.print(f"[red]✗ {result.error_message}[/red]")
        return result

    console.print("[green]✓ 确认是Git仓库[/green]")
    result.steps_completed.append("确认Git仓库")

    # 检查是否有提交
    commit_count = get_commit_count(repo_path)
    if commit_count == 0:
        console.print("[yellow]⚠ 仓库没有任何提交，将跳过同步[/yellow]")
        result.skipped = True
        result.error_message = "仓库无提交记录"
        return result

    console.print(f"[dim]  提交数量: {commit_count}[/dim]")

    # 获取当前分支
    current_branch = get_current_branch(repo_path)
    if current_branch:
        console.print(f"[dim]  当前分支: {current_branch}[/dim]")

    # 步骤2: 检查是否已关联 Gitee 远程仓库
    has_remote, remote_url, existing_remote_name = has_gitee_remote(repo_path)

    # 确定使用的远程名称
    if has_remote and existing_remote_name:
        remote_name = existing_remote_name
    else:
        remote_name = config["sync"].get("local_remote_name", "origin")

    if has_remote:
        console.print("[green]✓ 已关联Gitee远程仓库[/green]")
        console.print(f"[dim]  远程名称: {remote_name}[/dim]")
        console.print(f"[dim]  远程URL: {remote_url}[/dim]")
        result.steps_completed.append("已有Gitee远程")
        result.gitee_url = remote_url or ""
        gitee_ssh_url = remote_url
    else:
        console.print("[yellow]○ 未关联Gitee远程仓库[/yellow]")

        # 步骤3: 检查 Gitee 仓库是否存在
        console.print("[cyan]→ 检查Gitee仓库是否存在...[/cyan]")

        if dry_run:
            console.print("[dim]  [DRY RUN] 模拟API检查，设为不存在并自动创建[/dim]")
            owner = gitee_client.organization if gitee_client.organization else gitee_client.username
            gitee_ssh_url = (
                f"git@gitee.com:{owner}/{repo_name}.git"
            )
            exists = False
        else:
            exists, gitee_ssh_url, error = (
                gitee_client.check_repository_exists(repo_name)
            )

            if error:
                result.error_message = f"检查仓库失败: {error}"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result

        if exists:
            console.print("[green]✓ Gitee仓库已存在[/green]")
            result.steps_completed.append("仓库已存在")
        else:
            # 阻断非自动创建
            auto_create = config["sync"].get("auto_create_repo", True)
            if not auto_create:
                result.error_message = "Gitee仓库不存在，且未开启自动创建 (auto_create_repo)"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result

            # 步骤4: 创建 Gitee 仓库
            console.print(
                "[yellow]○ Gitee仓库不存在，开始创建...[/yellow]"
            )

            description = config["sync"].get(
                "repo_description", ""
            )
            private = config["sync"].get("private", True)

            if dry_run:
                console.print("[dim]  [DRY RUN] 跳过API创建仓库[/dim]")
                success = True
                error = None
            else:
                owner_type = "org" if gitee_client.organization else "user"
                owner_name = gitee_client.organization if gitee_client.organization else gitee_client.username
                success, gitee_ssh_url, error = (
                    gitee_client.create_repository(
                        repo_name=repo_name,
                        description=description,
                        private=private,
                        auto_init=False,
                        owner_type=owner_type,
                        owner_name=owner_name,
                    )
                )

            if not success:
                result.error_message = f"创建仓库失败: {error}"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result

            console.print("[green]✓ 成功创建Gitee仓库[/green]")
            result.steps_completed.append("创建仓库")

        result.gitee_url = gitee_ssh_url or ""
        console.print(f"[dim]  仓库URL: {gitee_ssh_url}[/dim]")

        # 步骤5: 关联远程仓库
        console.print("[cyan]→ 关联远程仓库...[/cyan]")

        if dry_run:
            console.print("[dim]  [DRY RUN] 跳过添加远程[/dim]")
        else:
            success, error = add_remote(
                repo_path, gitee_ssh_url or "", remote_name
            )

            if not success:
                result.error_message = f"关联远程仓库失败: {error}"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result

        console.print("[green]✓ 成功关联远程仓库[/green]")
        result.steps_completed.append("关联远程")

    # 步骤6: 检查并提交未提交的变更
    has_changes, changed_files = has_uncommitted_changes(repo_path)

    if has_changes:
        console.print(
            f"[yellow]○ 检测到未提交的变更 ({len(changed_files)}个文件)[/yellow]"
        )

        if dry_run:
            console.print("[dim]  [DRY RUN] 跳过提交[/dim]")
        else:
            commit_message = config["sync"].get(
                "commit_message", "backup:备份代码"
            )
            success, error = commit_all_changes(repo_path, commit_message)

            if not success:
                result.error_message = f"提交变更失败: {error}"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result

            console.print("[green]✓ 成功提交变更[/green]")
            result.steps_completed.append("提交变更")
    else:
        console.print("[dim]  没有未提交的变更[/dim]")

    # 步骤7: 推送到 Gitee
    console.print("[cyan]→ 推送到Gitee...[/cyan]")

    if dry_run:
        console.print("[dim]  [DRY RUN] 跳过推送[/dim]")
    else:
        success, error = push_to_remote(
            repo_path,
            remote_name=remote_name,
            branch=current_branch,
            set_upstream=True,
        )

        if not success:
            result.error_message = f"推送失败: {error}"
            console.print(f"[red]✗ {result.error_message}[/red]")
            return result

    console.print("[green]✓ 成功推送到Gitee[/green]")
    result.steps_completed.append("推送到远程")

    result.success = True
    return result


def print_summary(results: list[SyncResult]) -> None:
    """打印同步结果摘要。"""
    console.print("\n" + "=" * 80)
    console.print("\n[bold]同步完成！统计信息：[/bold]\n")

    successful = [r for r in results if r.success]
    skipped = [r for r in results if r.skipped]
    failed = [r for r in results if not r.success and not r.skipped]

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("状态", style="cyan", width=12)
    table.add_column("数量", justify="right", style="green")

    table.add_row("总计", str(len(results)))
    table.add_row("成功", f"[green]{len(successful)}[/green]")
    table.add_row("跳过", f"[yellow]{len(skipped)}[/yellow]")
    table.add_row("失败", f"[red]{len(failed)}[/red]")

    console.print(table)

    if successful:
        console.print("\n[bold green]✓ 成功同步的仓库:[/bold green]")
        for result in successful:
            console.print(f"  • {result.repo_path.name}")
            console.print(f"    [dim]{result.gitee_url}[/dim]")

    if skipped:
        console.print("\n[bold yellow]○ 跳过的仓库:[/bold yellow]")
        for result in skipped:
            console.print(
                f"  • {result.repo_path.name} - {result.error_message}"
            )

    if failed:
        console.print("\n[bold red]✗ 失败的仓库:[/bold red]")
        for result in failed:
            console.print(f"  • {result.repo_path.name}")
            console.print(f"    [red]{result.error_message}[/red]")


def sync(
    directories: list[Path] = typer.Argument(
        None,
        help="要同步的仓库目录路径",
        exists=True,
        file_okay=False,
        resolve_path=True,
    ),
    from_file: Path | None = typer.Option(
        None,
        "--from-file",
        "-f",
        help="从文件读取目录列表（每行一个路径）",
        exists=True,
        resolve_path=True,
    ),
    config_file: Path = typer.Option(
        "config.yaml",
        "--config",
        "-c",
        help="配置文件路径",
        resolve_path=True,
    ),
    env_file: Path = typer.Option(
        ".env",
        "--env-file",
        help="环境变量文件路径",
        resolve_path=True,
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="空运行模式，不实际执行操作",
    ),
    username: Optional[str] = typer.Option(
        None,
        "--username",
        help="Gitee 用户名 (优先于配置文件。注：若指定了 organization，将优先在组织空间下同步与创建仓库)",
    ),
    organization: Optional[str] = typer.Option(
        None,
        "--organization",
        help="Gitee 组织名 (优先于配置文件。注：organization 优先级高于 username，即指定后将同步到组织空间而不是个人空间)",
    ),
    auto_create_repo: Optional[bool] = typer.Option(
        None,
        "--auto-create-repo/--no-auto-create-repo",
        help="是否在远程不存在时自动创建 (优先于配置文件)",
    ),
    repo_description: Optional[str] = typer.Option(
        None,
        "--repo-description",
        help="自动创建时的仓库描述 (优先于配置文件)",
    ),
    name_suffix: Optional[str] = typer.Option(
        None,
        "--name-suffix",
        help="备份时仓库名后缀 (优先于配置文件)",
    ),
    commit_message: Optional[str] = typer.Option(
        None,
        "--commit-message",
        help="自动备份的 Commit 消息 (优先于配置文件)",
    ),
    local_remote_name: Optional[str] = typer.Option(
        None,
        "--local-remote-name",
        help="本地 Git 关联的远程分支名 (优先于配置文件)",
    ),
    private: Optional[bool] = typer.Option(
        None,
        "--private/--public",
        help="自动创建的仓库是否私有 (优先于配置文件)",
    ),
) -> None:
    """同步本地 Git 仓库到 Gitee。"""
    # 1. 加载环境变量
    if env_file.exists():
        load_dotenv(env_file)

    # 2. 读取/获取 Access Token 凭证 (安全第一：若环境无，则隐式交互输入)
    access_token = os.getenv("GITEE_ACCESS_TOKEN")
    if not access_token:
        access_token = typer.prompt(
            "未检测到 GITEE_ACCESS_TOKEN，请输入您的 Gitee 个人令牌",
            hide_input=True,
        )
        if not access_token:
            console.print("[red]错误: Gitee 个人访问令牌不能为空[/red]")
            raise typer.Exit(code=1)

    # 3. 加载配置文件并进行优先级合并
    config = load_config(config_file if config_file.exists() else None)
    sync_cfg = config.get("sync", {})

    # 凭证后备链
    final_username = (
        username
        or sync_cfg.get("username")
        or os.getenv("GITEE_USERNAME")
    )
    final_org = (
        organization
        or sync_cfg.get("organization")
        or os.getenv("GITEE_ORGANIZATION")
    )

    if not final_username:
        # 如果依然没有 username，交互提问
        final_username = Prompt.ask("[bold yellow]请输入您的 Gitee 用户名[/bold yellow]")
        if not final_username:
            console.print("[red]错误: Gitee 用户名不能为空[/red]")
            raise typer.Exit(code=1)

    # 细粒度参数合并
    final_auto_create_repo = (
        auto_create_repo
        if auto_create_repo is not None
        else sync_cfg.get("auto_create_repo", True)
    )
    final_repo_description = (
        repo_description
        if repo_description is not None
        else sync_cfg.get("repo_description", "")
    )
    final_name_suffix = (
        name_suffix
        if name_suffix is not None
        else sync_cfg.get("name_suffix", "")
    )
    final_commit_message = (
        commit_message
        if commit_message is not None
        else sync_cfg.get("commit_message", "backup:备份代码")
    )
    final_local_remote_name = (
        local_remote_name
        if local_remote_name is not None
        else sync_cfg.get("local_remote_name", "origin")
    )
    final_private = (
        private
        if private is not None
        else sync_cfg.get("private", True)
    )

    # 重组出一个干净的最终合并配置字典，供 sync_repository 内部逻辑读取
    final_config = {
        "sync": {
            "username": final_username,
            "organization": final_org,
            "auto_create_repo": final_auto_create_repo,
            "repo_description": final_repo_description,
            "name_suffix": final_name_suffix,
            "commit_message": final_commit_message,
            "local_remote_name": final_local_remote_name,
            "private": final_private,
        }
    }

    # 收集目录列表
    dirs = resolve_directories(directories, from_file)

    if not dirs:
        console.print("[red]错误: 没有指定要同步的目录[/red]")
        raise typer.Exit(code=1)

    # 显示配置信息
    info_text = f"[bold]Gitee仓库同步工具[/bold]\n\n用户名: {final_username}\n"
    if final_org:
        info_text += f"组织: {final_org}\n"
    info_text += (
        f"仓库数量: {len(dirs)}\n"
        f"模式: {'[yellow]空运行[/yellow]' if dry_run else '[green]正常[/green]'}"
    )
    console.print(Panel.fit(info_text, border_style="cyan"))

    # 创建 Gitee 客户端
    gitee_client = GiteeAPIClient(access_token, final_username, final_org)

    # 验证 token
    console.print("\n[cyan]验证Gitee访问令牌...[/cyan]")
    if dry_run and access_token == "mock_token":
        console.print("[yellow]⚠ 空运行模式且使用 mock_token，跳过真实 Token 验证[/yellow]")
        user_data = {"name": final_username}
    else:
        success, user_data, error = gitee_client.get_user_info()
        if not success:
            console.print(f"[red]✗ Token验证失败: {error}[/red]")
            raise typer.Exit(code=1)

    console.print("[green]✓ Token验证成功[/green]")
    if user_data:
        console.print(
            f"[dim]  用户: {user_data.get('name', final_username)}[/dim]"
        )

    # 同步所有仓库
    results: list[SyncResult] = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("同步进度", total=len(dirs))

        for repo_path in dirs:
            result = sync_repository(
                repo_path, gitee_client, final_config, dry_run
            )
            results.append(result)
            progress.advance(task)

    # 打印摘要
    print_summary(results)

    # 返回状态码
    failed_count = len(
        [r for r in results if not r.success and not r.skipped]
    )
    if failed_count > 0:
        raise typer.Exit(code=1)
