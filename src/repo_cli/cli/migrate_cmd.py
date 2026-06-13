"""
批量镜像迁移命令

批量将源用户或源组织名下的所有代码仓库，镜像迁移到目标用户或目标组织，
并完整保留所有分支、提交历史和标签（Tag）。
"""

import os
import shutil
import tempfile
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table
from rich.prompt import Prompt, Confirm

from repo_cli.core.config import load_config
from repo_cli.core.platform import get_platform_client

console = Console()


def check_git_env() -> bool:
    """检查本地 Git 命令行环境是否可用。"""
    try:
        result = subprocess.run(
            ["git", "--version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def migrate_single_repo(
    client,
    source_org: str,
    source_type: str,
    target_org: str,
    target_type: str,
    repo: dict,
    temp_base_dir: str,
    skip_existing: bool = True,
    dry_run: bool = False,
):
    """迁移单个仓库（API新建 + Git 镜像推送）。"""
    name = repo.get("name")
    path = repo.get("path")
    description = repo.get("description", "")
    is_private = repo.get("private", False)

    console.print(
        f"\n[bold blue]>>>> 开始迁移仓库: {name} ({path}) <<<<[/bold blue]"
    )

    # 1. 在目标空间下创建仓库
    repo_existed = False
    if dry_run:
        console.print(
            f" [dim][DRY RUN] 模拟在目标空间 '{target_org}' ({target_type}) 中创建新仓库: {path}[/dim]"
        )
        status = True
        error = None
    else:
        with console.status(
            f"[bold yellow]正在目标空间创建空仓库 '{path}'...[/bold yellow]"
        ):
            status, _, error = client.create_repository(
                repo_name=name,
                description=description,
                private=is_private,
                auto_init=False,
                owner_type=target_type,
                owner_name=target_org,
            )

    if status:
        if not dry_run:
            console.print(
                f" [green]✓[/green] 成功在目标空间 '{target_org}' ({target_type}) 中创建新仓库: {path}"
            )
    elif error and ("already in use" in error or "已存在" in error):
        console.print(
            f" [yellow]![/yellow] 目标空间 '{target_org}' 中已存在同名仓库: {path}"
        )
        repo_existed = True
        if skip_existing:
            console.print(
                f" [yellow]![/yellow] 设置了跳过已存在仓库，代码同步已跳过。"
            )
            return "skipped", "目标仓库已存在，跳过同步"
    else:
        console.print(
            f" [red]✗[/red] 在目标空间创建仓库 '{path}' 失败: {error}"
        )
        return "failed", f"创建目标仓库失败: {error}"

    # 2. 同步代码
    # 利用 client.get_auth_clone_url 获取带凭证的 clone/push url
    source_url = client.get_auth_clone_url(source_org, path)
    target_url = client.get_auth_clone_url(target_org, path)

    if dry_run:
        safe_src = source_url.replace(client.access_token, "******") if client.access_token else source_url
        safe_tgt = target_url.replace(client.access_token, "******") if client.access_token else target_url
        console.print(
            f" [dim][DRY RUN] 模拟克隆源仓库: {safe_src}[/dim]"
        )
        console.print(
            f" [dim][DRY RUN] 模拟推送镜像至目标仓库: {safe_tgt}[/dim]"
        )
        console.print(f" [dim][DRY RUN] 仓库 '{path}' 代码迁移成功！[/dim]")
        return (
            "success",
            "迁移成功 (DRY RUN 模拟)",
        )

    temp_repo_dir = tempfile.mkdtemp(dir=temp_base_dir, prefix=f"git-{path}-")

    try:
        # A. 克隆源裸仓库
        with console.status(
            f"[bold cyan]正在克隆源仓库 '{path}'...[/bold cyan]"
        ):
            clone_cmd = ["git", "clone", "--mirror", source_url, temp_repo_dir]
            result_clone = subprocess.run(
                clone_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

        if result_clone.returncode != 0:
            stderr_clean = result_clone.stderr.replace(
                client.access_token, "******"
            )
            console.print(f" [red]✗[/red] 克隆源仓库失败: {stderr_clean.strip()}")
            return "failed", f"Git 克隆失败: {stderr_clean.strip()}"

        # B. 推送至目标裸仓库
        with console.status(
            f"[bold cyan]正在推送镜像至目标仓库 '{path}'...[/bold cyan]"
        ):
            push_cmd = ["git", "push", "--mirror", target_url]
            result_push = subprocess.run(
                push_cmd,
                cwd=temp_repo_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

        if result_push.returncode != 0:
            stderr_clean = result_push.stderr.replace(
                client.access_token, "******"
            )
            console.print(f" [red]✗[/red] 推送目标仓库失败: {stderr_clean.strip()}")
            return "failed", f"Git 推送失败: {stderr_clean.strip()}"

        console.print(f" [green]✓[/green] 仓库 '{path}' 代码迁移成功！")
        return (
            "success",
            "迁移成功" + (" (强制覆盖已存在仓库)" if repo_existed else ""),
        )

    except Exception as e:
        err_str = str(e).replace(client.access_token, "******")
        console.print(f" [red]✗[/red] 迁移过程发生异常: {err_str}")
        return "failed", f"发生异常: {err_str}"
    finally:
        if os.path.exists(temp_repo_dir):
            shutil.rmtree(temp_repo_dir, ignore_errors=True)


def migrate(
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
    source: Optional[str] = typer.Option(
        None, "--source", "-s", help="源空间标识 (Source Org/User Path)"
    ),
    source_type: Optional[str] = typer.Option(
        None, "--source-type", help="源空间类型 ('org' 组织 或 'user' 用户)"
    ),
    target: Optional[str] = typer.Option(
        None, "--target", "-d", help="目标空间标识 (Target Org/User Path)"
    ),
    target_type: Optional[str] = typer.Option(
        None, "--target-type", help="目标空间类型 ('org' 组织 或 'user' 用户)"
    ),
    include: Optional[str] = typer.Option(
        None,
        "--include",
        "-i",
        help="指定只迁移的仓库标识 (path)，多个用英文逗号分隔",
    ),
    exclude: Optional[str] = typer.Option(
        None,
        "--exclude",
        "-e",
        help="指定排除迁移的仓库标识 (path)，多个用英文逗号分隔",
    ),
    skip_existing: Optional[bool] = typer.Option(
        None,
        "--skip-existing/--no-skip-existing",
        help="如果目标仓库已存在，是否跳过代码同步",
    ),
):
    """批量从 Gitee 源空间（组织或用户）迁移仓库到目标空间（组织或用户）。"""
    # 检查 Git 环境
    if not check_git_env():
        console.print(
            "[bold red]错误：本地未检测到 Git 命令行工具，请先安装 Git 并配置环境变量。[/bold red]"
        )
        raise typer.Exit(1)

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
    mig_cfg = config.get("migrate", {})

    # 优先级合并：命令行参数 > 配置文件配置 > 默认值/环境变量
    final_source = (
        source
        or mig_cfg.get("source")
        or os.getenv("GITEE_MIGRATE_SOURCE")
    )
    final_source_type = (
        source_type
        or mig_cfg.get("source_type")
        or os.getenv("GITEE_MIGRATE_SOURCE_TYPE")
        or "org"
    )
    final_target = (
        target
        or mig_cfg.get("target")
        or os.getenv("GITEE_MIGRATE_TARGET")
    )
    final_target_type = (
        target_type
        or mig_cfg.get("target_type")
        or os.getenv("GITEE_MIGRATE_TARGET_TYPE")
        or "org"
    )
    final_skip_existing = (
        skip_existing
        if skip_existing is not None
        else mig_cfg.get("skip_existing", True)
    )

    # 参数交互输入兜底
    if not final_source:
        final_source = Prompt.ask(
            "[bold yellow]请输入源空间标识 (Source Org/User Path)[/bold yellow]"
        )
        if not source_type:
            final_source_type = Prompt.ask(
                "[bold yellow]请输入源空间类型[/bold yellow]",
                choices=["org", "user"],
                default=final_source_type,
            )

    if not final_target:
        final_target = Prompt.ask(
            "[bold yellow]请输入目标空间标识 (Target Org/User Path)[/bold yellow]"
        )
        if not target_type:
            final_target_type = Prompt.ask(
                "[bold yellow]请输入目标空间类型[/bold yellow]",
                choices=["org", "user"],
                default=final_target_type,
            )

    if not access_token or not final_source or not final_target:
        console.print(
            "[bold red]错误：Access Token、源空间与目标空间均不能为空。[/bold red]"
        )
        raise typer.Exit(1)

    # 实例化 Gitee 客户端
    client = get_platform_client("gitee", access_token, final_source)

    # 获取源仓库列表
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
            f"[bold green]正在获取源空间 '{final_source}' ({final_source_type}) 仓库列表...[/bold green]"
        ):
            success, repos, error = client.get_repositories(
                owner=final_source, owner_type=final_source_type
            )
            if not success:
                console.print(f"[bold red]错误：{error}[/bold red]")
                raise typer.Exit(1)

    if not repos:
        console.print(
            f"[bold yellow]源空间 '{final_source}' 下未找到任何仓库，迁移结束。[/bold yellow]"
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
            f"\n[green]✓[/green] 源空间 '[cyan]{final_source}[/cyan]' 下共找到 [bold]{len(repos)}[/bold] 个仓库："
        )
        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("序号", style="dim", width=6)
        table.add_column("仓库标识 (path)", style="cyan")
        table.add_column("仓库名称 (name)", style="green")
        for idx, r in enumerate(repos, start=1):
            table.add_row(str(idx), r.get("path"), r.get("name"))
        console.print(table)

        console.print("\n[bold]请选择仓库迁移模式：[/bold]")
        console.print("  [bold cyan]1[/bold cyan]. 迁移全部仓库 (默认)")
        console.print("  [bold cyan]2[/bold cyan]. 仅迁移指定的仓库")
        console.print("  [bold cyan]3[/bold cyan]. 排除指定的仓库")
        filter_choice = Prompt.ask("请输入选项 (1/2/3)", default="1")

        if filter_choice == "2":
            target_input = Prompt.ask(
                "请输入要迁移的仓库标识 (path)，多个请用英文逗号分隔"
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
            "[bold red]过滤后待迁移仓库列表为空，迁移结束。[/bold red]"
        )
        raise typer.Exit(0)

    # 汇总展示并进行确认
    console.print(
        f"\n[bold yellow]================ 迁移任务配置汇总 ================[/bold yellow]"
    )
    console.print(f" - 源 空 间: [cyan]{final_source}[/cyan] ({final_source_type})")
    console.print(f" - 目标空间: [cyan]{final_target}[/cyan] ({final_target_type})")
    console.print(
        f" - 已存在处理: [magenta]{'跳过同步' if final_skip_existing else '强制覆盖推送'}[/magenta]"
    )
    console.print(
        f" - 模    式: {'[yellow]空运行[/yellow]' if dry_run else '[green]正常[/green]'}"
    )
    console.print(f" - 待迁移仓库 (共 {len(repos)} 个):")
    for r in repos:
        console.print(f"    * {r.get('path')} ({r.get('name')})")
    console.print(
        f"[bold yellow]==================================================[/bold yellow]"
    )

    if not Confirm.ask("\n[bold yellow]确定要开始执行迁移吗？[/bold yellow]"):
        console.print("[bold yellow]操作已取消。[/bold yellow]")
        raise typer.Exit(0)

    # 创建本地临时迁移目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    temp_base_dir = tempfile.mkdtemp(dir=script_dir, prefix="migration_tmp_")

    success_list = []
    skipped_list = []
    failed_list = []

    try:
        for idx, repo in enumerate(repos, start=1):
            path = repo.get("path")
            console.print(
                f"\n[bold magenta][{idx}/{len(repos)}] 正在迁移 {path}...[/bold magenta]"
            )
            status, detail = migrate_single_repo(
                client=client,
                source_org=final_source,
                source_type=final_source_type,
                target_org=final_target,
                target_type=final_target_type,
                repo=repo,
                temp_base_dir=temp_base_dir,
                skip_existing=final_skip_existing,
                dry_run=dry_run,
            )

            if status == "success":
                success_list.append((path, detail))
            elif status == "skipped":
                skipped_list.append((path, detail))
            else:
                failed_list.append((path, detail))

    finally:
        if os.path.exists(temp_base_dir):
            shutil.rmtree(temp_base_dir, ignore_errors=True)

    # 输出结果总结表格
    console.print(
        "\n[bold green]==================================================[/bold green]"
    )
    console.print("[bold green]                迁移任务结束汇报[/bold green]")
    console.print(
        "[bold green]==================================================[/bold green]"
    )

    summary_table = Table(show_header=True, header_style="bold magenta")
    summary_table.add_column("仓库标识 (path)", style="cyan")
    summary_table.add_column("状态", style="bold")
    summary_table.add_column("详细描述", style="dim")

    for name, detail in success_list:
        summary_table.add_row(name, "[green]迁移成功[/green]", detail)
    for name, detail in skipped_list:
        summary_table.add_row(name, "[yellow]已跳过[/yellow]", detail)
    for name, detail in failed_list:
        summary_table.add_row(name, "[red]迁移失败[/red]", detail)

    console.print(summary_table)
    console.print(
        f" [bold]汇报时间[/bold]: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    console.print(
        "[bold green]==================================================[/bold green]"
    )
