"""
Repo Sync CLI 主应用

统一入口，注册所有子命令。
"""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from repo_cli import __version__
from repo_cli.cli.sync_cmd import sync
from repo_cli.cli.init_cmd import init
from repo_cli.cli.remote_cmd import remote_app
from repo_cli.cli.migrate_cmd import migrate
from repo_cli.cli.delete_cmd import delete
from repo_cli.core.config import load_config

console = Console()

app = typer.Typer(
    name="repo-cli",
    help="自动同步本地 Git 仓库到远程托管平台的命令行工具。",
    no_args_is_help=True,
    rich_markup_mode="rich",
)


def _version_callback(value: bool) -> None:
    """显示版本号并退出。"""
    if value:
        console.print(
            f"[bold cyan]repo-cli[/bold cyan] version [green]{__version__}[/green]"
        )
        raise typer.Exit()


@app.callback()
def main_callback(
    version: Optional[bool] = typer.Option(
        None,
        "--version",
        "-V",
        help="显示版本号",
        callback=_version_callback,
        is_eager=True,
    ),
) -> None:
    """Repo CLI - 批量管理本地与远程 Git 仓库的工具箱。"""


# 创建 Gitee 平台命令组
gitee_app = typer.Typer(
    name="gitee",
    help="Gitee 平台仓库备份及组织管理（同步、迁移、删除）。",
    no_args_is_help=True,
)

gitee_app.command("sync")(sync)
gitee_app.command("migrate")(migrate)
gitee_app.command("delete")(delete)

# 注册顶级子命令
app.add_typer(gitee_app, name="gitee")
app.command("init")(init)
app.add_typer(remote_app, name="remote")


# config 子命令组
config_app = typer.Typer(
    name="config",
    help="查看配置信息。",
    no_args_is_help=True,
)


@config_app.command("show")
def config_show(
    config_file: Path = typer.Option(
        "config.yaml",
        "--config",
        "-c",
        help="配置文件路径",
        resolve_path=True,
    ),
) -> None:
    """显示当前生效的配置。"""
    config = load_config(config_file if config_file.exists() else None)

    console.print(
        Panel.fit(
            "[bold]当前生效的配置文件内容[/bold]"
            + (
                f"\n[dim]配置文件: {config_file}[/dim]"
                if config_file.exists()
                else "\n[yellow]未找到配置文件，显示默认配置[/yellow]"
            ),
            border_style="cyan",
        )
    )

    # 1. Sync 备份配置表格
    sync_config = config.get("sync", {})
    sync_table = Table(
        title="备份同步配置 (gitee sync)", show_header=True, header_style="bold magenta"
    )
    sync_table.add_column("配置项", style="cyan")
    sync_table.add_column("配置值", style="green")

    sync_table.add_row("用户名", sync_config.get("username", ""))
    sync_table.add_row("默认组织", sync_config.get("organization", "") or "(空，个人空间)")
    sync_table.add_row("自动创建远程库", str(sync_config.get("auto_create_repo", True)))
    sync_table.add_row("仓库描述", sync_config.get("repo_description", ""))
    sync_table.add_row("命名后缀", sync_config.get("name_suffix", "") or "(无)")
    sync_table.add_row("备份提交信息", sync_config.get("commit_message", ""))
    sync_table.add_row("本地远程关联名", sync_config.get("local_remote_name", ""))
    sync_table.add_row("私有属性", str(sync_config.get("private", True)))
    console.print(sync_table)

    # 2. Migrate 迁移配置表格
    migrate_config = config.get("migrate", {})
    mig_table = Table(
        title="镜像迁移配置 (gitee migrate)", show_header=True, header_style="bold magenta"
    )
    mig_table.add_column("配置项", style="cyan")
    mig_table.add_column("配置值", style="green")
    mig_table.add_row("默认源所有者", migrate_config.get("source", "") or "(空)")
    mig_table.add_row("默认源空间类型", migrate_config.get("source_type", "org"))
    mig_table.add_row("默认目标所有者", migrate_config.get("target", "") or "(空)")
    mig_table.add_row("默认目标空间类型", migrate_config.get("target_type", "org"))
    mig_table.add_row("仓库已存在时跳过", str(migrate_config.get("skip_existing", True)))
    console.print(mig_table)

    # 3. Delete 物理删除配置表格
    delete_config = config.get("delete", {})
    del_table = Table(
        title="批量物理删除配置 (gitee delete)", show_header=True, header_style="bold magenta"
    )
    del_table.add_column("配置项", style="cyan")
    del_table.add_column("配置值", style="green")
    del_table.add_row("默认空间所有者", delete_config.get("owner", "") or "(空)")
    del_table.add_row("默认空间类型", delete_config.get("owner_type", "org"))
    del_table.add_row("默认跳过确认锁", str(delete_config.get("force", False)))
    console.print(del_table)

    # 4. Init 本地初始化配置
    init_config = config.get("init", {})
    exclude_list = init_config.get("exclude", [])
    console.print(
        Panel(
            f"[bold cyan]本地初始化默认排除目录 (init):[/bold cyan]\n[dim]{', '.join(exclude_list)}[/dim]",
            border_style="magenta",
        )
    )


app.add_typer(config_app, name="config")


def main() -> None:
    """CLI 入口函数。"""
    app()


if __name__ == "__main__":
    main()
