"""
init 子命令 - 批量初始化 Git 仓库

对应原 init_git_repos.py 的全部功能。
"""

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from repo_cli.core.git import is_git_repository, init_git_repository
from repo_cli.core.config import load_config

console = Console()

# 默认排除的目录名称列表
DEFAULT_EXCLUDE_DIRS: set[str] = {
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".git",
    ".idea",
    ".vscode",
    "build",
    "dist",
    ".egg-info",
}


def process_directory(
    root_path: Path,
    exclude_dirs: set[str] | None = None,
    max_depth: int = 2,
    dry_run: bool = False,
) -> tuple[list[Path], list[Path], list[Path], list[Path]]:
    """
    处理指定目录，检查并初始化 Git 仓库。

    递归搜索子目录，当父目录是 Git 仓库时跳过子目录。

    Args:
        root_path: 根目录路径
        exclude_dirs: 要排除的目录名称集合
        max_depth: 最大搜索深度（1=仅一级子目录，2=两级子目录）

    Returns:
        四个列表的元组：
        - 已存在的 Git 仓库路径列表
        - 新初始化的 Git 仓库路径列表
        - 初始化失败的路径列表
        - 被排除的路径列表
    """
    if exclude_dirs is None:
        exclude_dirs = set()

    existing_repos: list[Path] = []
    new_repos: list[Path] = []
    failed_repos: list[Path] = []
    excluded_dirs: list[Path] = []

    if not root_path.exists():
        console.print(f"[red]错误: 目录不存在: {root_path}[/red]")
        return existing_repos, new_repos, failed_repos, excluded_dirs

    if not root_path.is_dir():
        console.print(f"[red]错误: 路径不是目录: {root_path}[/red]")
        return existing_repos, new_repos, failed_repos, excluded_dirs

    console.print(f"\n开始处理目录: [bold]{root_path}[/bold]")
    console.print(f"搜索深度: {max_depth} 级\n")

    if exclude_dirs:
        console.print(
            f"排除目录: [dim]{', '.join(sorted(exclude_dirs))}[/dim]\n"
        )

    console.print("=" * 80)

    if max_depth == 0:
        if is_git_repository(root_path):
            console.print("[blue]ℹ 已是Git仓库[/blue]")
            existing_repos.append(root_path)
        else:
            console.print("[yellow]→ 不是Git仓库，开始初始化...[/yellow]")
            if dry_run:
                console.print("  [dim]⤷ [DRY RUN] 跳过实际 git init[/dim]")
                new_repos.append(root_path)
            else:
                if init_git_repository(root_path):
                    console.print("  [green]✓ 初始化成功[/green]")
                    new_repos.append(root_path)
                else:
                    console.print("  [red]✗ 初始化失败[/red]")
                    failed_repos.append(root_path)
        return existing_repos, new_repos, failed_repos, excluded_dirs

    def process_level(
        current_path: Path, depth: int, indent: str = ""
    ) -> None:
        """递归处理目录层级"""
        try:
            all_subdirs = [d for d in current_path.iterdir() if d.is_dir()]
        except PermissionError:
            console.print(
                f"{indent}[red]✗ 权限被拒绝: {current_path}[/red]"
            )
            return

        subdirs: list[Path] = []
        for d in all_subdirs:
            if d.name in exclude_dirs:
                excluded_dirs.append(d)
            else:
                subdirs.append(d)

        for subdir in sorted(subdirs):
            relative_path = subdir.relative_to(root_path)
            console.print(f"{indent}[bold][{relative_path}][/bold]")

            if is_git_repository(subdir):
                console.print(f"{indent}  [blue]ℹ 已是Git仓库[/blue]")
                existing_repos.append(subdir)
                console.print(f"{indent}  [dim]⊳ 跳过子目录搜索[/dim]")
            else:
                has_processable_children = False

                if depth < max_depth:
                    try:
                        child_subdirs = [
                            d
                            for d in subdir.iterdir()
                            if d.is_dir() and d.name not in exclude_dirs
                        ]
                        if child_subdirs:
                            has_processable_children = True
                    except (PermissionError, OSError):
                        pass

                if has_processable_children:
                    console.print(
                        f"{indent}  [yellow]→ 不是Git仓库，检测到子目录...[/yellow]"
                    )
                    console.print(f"{indent}  [dim]⤷ 搜索子目录...[/dim]")
                    process_level(subdir, depth + 1, indent + "    ")
                    console.print(
                        f"{indent}  [dim]⊳ 子目录已处理，跳过当前目录初始化[/dim]"
                    )
                else:
                    console.print(
                        f"{indent}  [yellow]→ 不是Git仓库，开始初始化...[/yellow]"
                    )
                    if dry_run:
                        console.print(
                            f"{indent}  [dim]⤷ [DRY RUN] 跳过实际 git init[/dim]"
                        )
                        new_repos.append(subdir)
                    else:
                        if init_git_repository(subdir):
                            console.print(
                                f"{indent}  [green]✓ 初始化成功[/green]"
                            )
                            new_repos.append(subdir)
                        else:
                            console.print(
                                f"{indent}  [red]✗ 初始化失败[/red]"
                            )
                            failed_repos.append(subdir)

            console.print()

    process_level(root_path, 1)

    return existing_repos, new_repos, failed_repos, excluded_dirs


def _print_summary(
    existing_repos: list[Path],
    new_repos: list[Path],
    failed_repos: list[Path],
    excluded_dirs: list[Path],
) -> None:
    """打印处理结果摘要。"""
    console.print("=" * 80)
    console.print("\n[bold]处理完成！统计信息：[/bold]\n")

    total = len(existing_repos) + len(new_repos) + len(failed_repos)

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("状态", style="cyan", width=20)
    table.add_column("数量", justify="right", style="green")

    table.add_row("总计处理子目录", str(total))
    table.add_row("已存在的Git仓库", f"[blue]{len(existing_repos)}[/blue]")
    table.add_row("新初始化的Git仓库", f"[green]{len(new_repos)}[/green]")
    table.add_row("初始化失败", f"[red]{len(failed_repos)}[/red]")
    if excluded_dirs:
        table.add_row("已排除", f"[dim]{len(excluded_dirs)}[/dim]")

    console.print(table)

    if existing_repos:
        console.print("\n[bold blue]ℹ 已存在的Git仓库:[/bold blue]")
        for repo in existing_repos:
            console.print(f"  {repo}")

    if new_repos:
        console.print("\n[bold green]✓ 新初始化的Git仓库:[/bold green]")
        for repo in new_repos:
            console.print(f"  {repo}")

    if failed_repos:
        console.print("\n[bold red]✗ 初始化失败的目录:[/bold red]")
        for repo in failed_repos:
            console.print(f"  {repo}")

    all_repos = existing_repos + new_repos
    if all_repos:
        console.print(
            "\n[bold]完整的Git仓库路径列表 (所有成功的仓库):[/bold]"
        )
        console.print("=" * 80)
        for repo in sorted(all_repos):
            console.print(f"  {repo}")


def init(
    directory: Path | None = typer.Argument(
        None,
        help="要处理的目标目录路径",
        exists=True,
        file_okay=False,
        resolve_path=True,
    ),
    exclude: list[str] | None = typer.Option(
        None,
        "--exclude",
        "-e",
        help="要排除的目录名称（可指定多个）",
    ),
    no_default_exclude: bool = typer.Option(
        False,
        "--no-default-exclude",
        help="不使用默认排除列表",
    ),
    show_default_exclude: bool = typer.Option(
        False,
        "--show-default-exclude",
        help="显示默认排除列表并退出",
    ),
    config_file: Path = typer.Option(
        "config.yaml",
        "--config",
        "-c",
        help="配置文件路径",
        resolve_path=True,
    ),
    max_depth: int | None = typer.Option(
        None,
        "--max-depth",
        "-d",
        help="最大递归深度（0=当前目录，1=直接子目录，2=二级子目录，以此类推）",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="空运行模式，仅预览操作而不实际执行",
    ),
) -> None:
    """批量检查并初始化 Git 仓库。

    递归扫描目标目录的子目录，对非 Git 仓库的目录执行 git init。
    当父目录已是 Git 仓库时自动跳过子目录。
    """
    # 显示默认排除列表
    if show_default_exclude:
        console.print("[bold]默认排除的目录列表:[/bold]")
        for dirname in sorted(DEFAULT_EXCLUDE_DIRS):
            if dirname:
                console.print(f"  • {dirname}")
        raise typer.Exit()

    # 获取目标目录
    if directory is None:
        target_dir = typer.prompt("请输入要处理的目录路径")
        target_dir = target_dir.strip("\"'")
        target_path = Path(target_dir).resolve()
    else:
        target_path = directory

    # 加载配置文件并合并排除列表
    config = load_config(config_file if config_file.exists() else None)
    config_excludes = config.get("init", {}).get("exclude", [])

    exclude_dirs: set[str] = set()
    # 先从 config 加载
    if config_excludes:
        exclude_dirs.update(config_excludes)
    # 再由 CLI 选项追加
    if exclude:
        exclude_dirs.update(exclude)

    if not no_default_exclude:
        exclude_dirs.update(DEFAULT_EXCLUDE_DIRS)

    # 加载最大递归深度并合并优先链
    config_max_depth = config.get("init", {}).get("max_depth", 2)
    final_max_depth = max_depth if max_depth is not None else config_max_depth

    if dry_run:
        console.print("[yellow]空运行模式 (DRY RUN) - 不会实际修改磁盘文件[/yellow]\n")

    # 处理目录
    existing_repos, new_repos, failed_repos, excluded_dirs = (
        process_directory(target_path, exclude_dirs, max_depth=final_max_depth, dry_run=dry_run)
    )

    # 打印摘要
    _print_summary(existing_repos, new_repos, failed_repos, excluded_dirs)

    if failed_repos:
        raise typer.Exit(code=1)
