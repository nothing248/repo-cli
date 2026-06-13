"""
remote 子命令组 - 管理远程仓库配置

对应原 remove_gitee_remote.py 的全部功能。
"""

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from repo_cli.core.git import (
    has_gitee_remote,
    is_git_repository,
    remove_remote,
)
from repo_cli.utils import resolve_directories

console = Console()

# 创建 remote 子命令组
remote_app = typer.Typer(
    name="remote",
    help="管理本地仓库的远程仓库配置。",
    no_args_is_help=True,
)


def _process_repository(repo_path: Path, dry_run: bool = False) -> dict:
    """
    处理单个仓库，检查并移除 Gitee 远程关联。

    Args:
        repo_path: 仓库路径
        dry_run: 是否为空运行

    Returns:
        结果字典
    """
    result = {
        "repo_path": repo_path,
        "success": False,
        "skipped": False,
        "message": "",
    }

    console.print(f"\n[bold cyan]处理仓库: {repo_path.name}[/bold cyan]")

    if not is_git_repository(repo_path):
        result["message"] = "不是Git仓库"
        result["skipped"] = True
        console.print(f"[yellow]○ {result['message']}[/yellow]")
        return result

    has_remote, remote_url, remote_name = has_gitee_remote(repo_path)
    if not has_remote:
        result["message"] = "未关联Gitee远程仓库"
        result["skipped"] = True
        console.print(f"[yellow]○ {result['message']}[/yellow]")
        return result

    console.print(
        f"[green]发现Gitee远程仓库:[/green] {remote_name} -> {remote_url}"
    )

    if dry_run:
        result["message"] = "[DRY RUN] 跳过移除"
        result["success"] = True
        console.print(f"[dim]  {result['message']}[/dim]")
        return result

    success, error = remove_remote(repo_path, remote_name or "")
    if success:
        result["success"] = True
        result["message"] = f"已成功移除远程: {remote_name}"
        console.print(f"[green]✓ {result['message']}[/green]")
    else:
        result["message"] = f"移除失败: {error}"
        console.print(f"[red]✗ {result['message']}[/red]")

    return result


@remote_app.command("rm")
def rm(
    directories: list[Path] = typer.Argument(
        None,
        help="要处理的仓库目录路径",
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
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="空运行模式，不实际执行操作",
    ),
) -> None:
    """批量移除本地 Git 仓库的 Gitee 远程关联。"""
    dirs = resolve_directories(directories, from_file)

    if not dirs:
        console.print("[red]错误: 没有指定要处理的目录[/red]")
        raise typer.Exit(code=1)

    console.print(f"[bold]将处理 {len(dirs)} 个仓库[/bold]")
    if dry_run:
        console.print("[yellow]空运行模式 (DRY RUN)[/yellow]")

    results = []
    for repo_path in dirs:
        results.append(_process_repository(repo_path, dry_run))

    # 打印统计
    console.print("\n" + "=" * 60)
    console.print("[bold]执行结果统计[/bold]")

    successful = [
        r for r in results if r["success"] and not r["skipped"]
    ]
    skipped = [r for r in results if r["skipped"]]
    failed = [
        r for r in results if not r["success"] and not r["skipped"]
    ]

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("状态", style="cyan")
    table.add_column("数量", justify="right")
    table.add_row("总计", str(len(results)))
    table.add_row("成功移除", f"[green]{len(successful)}[/green]")
    table.add_row("跳过", f"[yellow]{len(skipped)}[/yellow]")
    table.add_row("失败", f"[red]{len(failed)}[/red]")
    console.print(table)

    if failed:
        console.print("\n[bold red]错误详情:[/bold red]")
        for r in failed:
            console.print(
                f"  • {r['repo_path'].name}: {r['message']}"
            )
        raise typer.Exit(code=1)
