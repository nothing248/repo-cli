"""
批量高危仓库删除命令

在指定的 Gitee 用户或组织空间下，批量物理删除经过过滤筛选后的仓库。
注意：本操作为物理删除且完全不可逆，请谨慎使用。
"""

from datetime import datetime
from pathlib import Path
from typing import Optional
import os

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm

from repo_cli.core.config import load_config
from repo_cli.core.platform import get_platform_client

console = Console()


def delete(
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
    owner: Optional[str] = typer.Option(
        None,
        "--owner",
        "-o",
        "--org",
        help="空间标识 (用户名或组织名)",
    ),
    owner_type: Optional[str] = typer.Option(
        None, "--owner-type", help="空间所有者类型 ('org' 组织 或 'user' 用户)"
    ),
    include: Optional[str] = typer.Option(
        None,
        "--include",
        "-i",
        help="指定只删除的仓库标识 (path)，多个用英文逗号分隔",
    ),
    exclude: Optional[str] = typer.Option(
        None,
        "--exclude",
        "-e",
        help="指定排除删除的仓库标识 (path)，多个用英文逗号分隔",
    ),
    force: Optional[bool] = typer.Option(
        None, "--force/--no-force", "-f", help="强制删除，无需二次输入确认"
    ),
):
    """批量在指定 Gitee 空间（组织或用户）下删除仓库。

    警告：此操作不可逆！
    """
    # 1. 加载环境变量
    if env_file.exists():
        load_dotenv(env_file)

    # 2. 读取/获取 Access Token 凭证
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
    del_cfg = config.get("delete", {})

    # 优先级合并：命令行参数 > 配置文件配置 > 默认值/环境变量
    final_owner = (
        owner
        or del_cfg.get("owner")
        or os.getenv("GITEE_DELETE_OWNER")
    )
    final_owner_type = (
        owner_type
        or del_cfg.get("owner_type")
        or os.getenv("GITEE_DELETE_OWNER_TYPE")
        or "org"
    )
    final_force = (
        force
        if force is not None
        else del_cfg.get("force", False)
    )

    # 参数交互输入兜底
    if not final_owner:
        final_owner = Prompt.ask(
            "[bold red]请输入目标删除的空间所有者标识 (Username/Org Path)[/bold red]"
        )
        if not owner_type:
            final_owner_type = Prompt.ask(
                "[bold red]请输入目标空间类型[/bold red]",
                choices=["org", "user"],
                default=final_owner_type,
            )

    if not access_token or not final_owner:
        console.print(
            "[bold red]错误：Access Token 与空间标识均不能为空。[/bold red]"
        )
        raise typer.Exit(1)

    # 实例化 Gitee 客户端
    client = get_platform_client("gitee", access_token, final_owner)

    # 获取空间仓库列表
    if dry_run and access_token == "mock_token":
        console.print("[yellow]⚠ 空运行模式且使用 mock_token，跳过真实获取仓库列表，生成 mock 数据[/yellow]")
        success = True
        repos = [
            {"name": "mock-repo-1", "path": "mock-repo-1", "description": "Mock repo 1", "private": True},
            {"name": "mock-repo-2", "path": "mock-repo-2", "description": "Mock repo 2", "private": False},
        ]
        error = None
    else:
        with console.status(
            f"[bold red]正在获取空间 '{final_owner}' ({final_owner_type}) 仓库列表...[/bold red]"
        ):
            success, repos, error = client.get_repositories(
                owner=final_owner, owner_type=final_owner_type
            )
            if not success:
                console.print(f"[bold red]错误：{error}[/bold red]")
                raise typer.Exit(1)

    if not repos:
        console.print(
            f"[bold yellow]空间 '{final_owner}' 下未找到任何仓库，删除结束。[/bold yellow]"
        )
        raise typer.Exit(0)

    # 过滤逻辑
    include_list = []
    exclude_list = []

    if include or exclude:
        if include:
            include_list = [x.strip() for x in include.split(",") if x.strip()]
        if exclude:
            exclude_list = [x.strip() for x in exclude.split(",") if x.strip()]
    else:
        # 交互式过滤
        console.print(
            f"\n[red]![/red] 空间 '[cyan]{final_owner}[/cyan]' ({final_owner_type}) 下共找到 [bold]{len(repos)}[/bold] 个仓库："
        )
        table = Table(show_header=True, header_style="bold red")
        table.add_column("序号", style="dim", width=6)
        table.add_column("仓库标识 (path)", style="cyan")
        table.add_column("仓库名称 (name)", style="green")
        for idx, r in enumerate(repos, start=1):
            table.add_row(str(idx), r.get("path"), r.get("name"))
        console.print(table)

        console.print("\n[bold red]请选择仓库删除模式：[/bold red]")
        console.print("  [bold red]1[/bold red]. 删除全部仓库")
        console.print("  [bold red]2[/bold red]. 仅删除指定的仓库")
        console.print("  [bold red]3[/bold red]. 排除指定的仓库")
        filter_choice = Prompt.ask("请输入选项 (1/2/3)", default="2")

        if filter_choice == "2":
            target_input = Prompt.ask(
                "请输入要删除的仓库标识 (path)，多个请用英文逗号分隔"
            )
            include_list = [
                x.strip() for x in target_input.split(",") if x.strip()
            ]
        elif filter_choice == "3":
            target_input = Prompt.ask(
                "请输入要排除的仓库标识 (path)，多个请用英文逗号分隔"
            )
            exclude_list = [
                x.strip() for x in target_input.split(",") if x.strip()
            ]

    # 执行过滤
    filtered_repos = []
    for r in repos:
        r_path = r.get("path")
        if include_list and r_path not in include_list:
            continue
        if exclude_list and r_path in exclude_list:
            continue
        filtered_repos.append(r)

    repos = filtered_repos

    if not repos:
        console.print(
            "[bold yellow]过滤后待删除仓库列表为空，删除结束。[/bold yellow]"
        )
        raise typer.Exit(0)

    # 高危警告与二次确认
    console.print(
        f"\n[bold red]⚠️  高危警告：您将要批量物理删除以下 {len(repos)} 个仓库！此操作不可逆！[/bold red]"
    )
    confirm_table = Table(show_header=True, header_style="bold red")
    confirm_table.add_column("待删除仓库标识 (path)", style="cyan")
    confirm_table.add_column("仓库名称 (name)", style="green")
    for r in repos:
        confirm_table.add_row(r.get("path"), r.get("name"))
    console.print(confirm_table)

    if not final_force:
        # 安全锁：强制手动输入空间标识以核对
        confirm_input = Prompt.ask(
            f"\n[bold red]请输入空间标识 [u]{final_owner}[/u] 进行确认删除[/bold red]"
        )
        if confirm_input != final_owner:
            console.print("[bold yellow]输入核对不一致，操作已取消。[/bold yellow]")
            raise typer.Exit(0)
    else:
        # force 模式下的双重确认防呆
        if not Confirm.ask(
            "[bold red]您指定了 --force 参数，确定要在不核对的情况下强制删除上述所有仓库吗？[/bold red]"
        ):
            console.print("[bold yellow]操作已取消。[/bold yellow]")
            raise typer.Exit(0)

    # 执行批量删除
    success_del = []
    failed_del = []

    for idx, repo in enumerate(repos, start=1):
        path = repo.get("path")
        if dry_run:
            console.print(
                f" [dim][DRY RUN] 模拟删除仓库: [cyan]{path}[/cyan] (成功)[/dim]"
            )
            success_del.append(path)
        else:
            with console.status(
                f"[bold red][{idx}/{len(repos)}] 正在删除仓库 {path}...[/bold red]"
            ):
                status, error = client.delete_repository(final_owner, path)

            if status:
                console.print(f" [green]✓[/green] 成功删除仓库: [cyan]{path}[/cyan]")
                success_del.append(path)
            else:
                console.print(
                    f" [red]✗[/red] 删除仓库 [cyan]{path}[/cyan] 失败: {error}"
                )
                failed_del.append((path, error))

    # 输出结果总结表格
    console.print(
        "\n[bold red]==================================================[/bold red]"
    )
    console.print("[bold red]                删除任务结果汇报[/bold red]")
    console.print(
        "[bold red]==================================================[/bold red]"
    )

    summary_table = Table(show_header=True, header_style="bold magenta")
    summary_table.add_column("仓库标识 (path)", style="cyan")
    summary_table.add_column("状态", style="bold")
    summary_table.add_column("原因/详情", style="dim")

    for name in success_del:
        summary_table.add_row(name, "[green]删除成功[/green]", "物理删除已完成" if not dry_run else "物理删除已模拟完成")
    for name, err in failed_del:
        summary_table.add_row(name, "[red]删除失败[/red]", err)

    console.print(summary_table)
    console.print(
        f" [bold]汇报时间[/bold]: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    console.print(
        "[bold red]==================================================[/bold red]"
    )
