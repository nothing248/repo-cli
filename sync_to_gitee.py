#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
自动同步本地Git仓库到Gitee

功能：
1. 基于目录列表，从目录名称获取Gitee仓库名称
2. 检查本地仓库是否已关联Gitee仓库
3. 通过Gitee API检查仓库是否存在，不存在则创建
4. 关联远程仓库
5. 自动提交未提交的变更
6. 推送到Gitee仓库
"""

import argparse
import sys
from pathlib import Path
from typing import List, Optional
import yaml
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.panel import Panel
from rich.table import Table
from dotenv import load_dotenv
import os

from gitee_api import GiteeAPIClient, GiteeAPIError
from git_operations import (
    is_git_repository,
    has_gitee_remote,
    add_remote,
    has_uncommitted_changes,
    commit_all_changes,
    push_to_remote,
    get_commit_count,
    get_current_branch
)


console = Console()


class SyncResult:
    """同步结果"""
    def __init__(self, repo_path: Path):
        self.repo_path = repo_path
        self.success = False
        self.skipped = False
        self.error_message = ""
        self.steps_completed = []
        self.gitee_url = ""


def load_config(config_path: Optional[Path] = None) -> dict:
    """
    加载配置文件
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        配置字典
    """
    default_config = {
        'repository': {
            'private': True,
            'auto_init': False,
            'default_description': '自动同步的仓库'
        },
        'git': {
            'commit_message': 'backup:备份代码',
            'remote_name': 'origin'
        }
    }
    
    if config_path and config_path.exists():
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                user_config = yaml.safe_load(f)
                # 合并配置
                if user_config:
                    default_config.update(user_config)
        except Exception as e:
            console.print(f"[yellow]警告: 加载配置文件失败: {e}[/yellow]")
    
    return default_config


def get_repo_name_from_path(repo_path: Path, config: dict) -> str:
    """
    从路径获取仓库名称
    
    Args:
        repo_path: 仓库路径
        config: 配置字典
        
    Returns:
        仓库名称（可能包含后缀）
    """
    base_name = repo_path.name
    name_suffix = config.get('repository', {}).get('name_suffix', '')
    
    if name_suffix:
        return f"{base_name}{name_suffix}"
    return base_name


def sync_repository(
    repo_path: Path,
    gitee_client: GiteeAPIClient,
    config: dict,
    dry_run: bool = False
) -> SyncResult:
    """
    同步单个仓库到Gitee
    
    Args:
        repo_path: 仓库路径
        gitee_client: Gitee API客户端
        config: 配置字典
        dry_run: 是否为空运行（不实际执行操作）
        
    Returns:
        同步结果
    """
    result = SyncResult(repo_path)
    repo_name = get_repo_name_from_path(repo_path, config)
    
    console.print(f"\n[bold cyan]处理仓库: {repo_name}[/bold cyan]")
    console.print(f"路径: {repo_path}")
    
    # 步骤1: 检查是否是Git仓库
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
    
    # 步骤2: 检查是否已关联Gitee远程仓库
    has_remote, remote_url, existing_remote_name = has_gitee_remote(repo_path)
    
    # 确定使用的远程名称：优先使用已存在的远程名称，否则使用配置文件中的名称
    if has_remote and existing_remote_name:
        remote_name = existing_remote_name
    else:
        remote_name = config['git'].get('remote_name', 'origin')
    
    if has_remote:
        console.print(f"[green]✓ 已关联Gitee远程仓库[/green]")
        console.print(f"[dim]  远程名称: {remote_name}[/dim]")
        console.print(f"[dim]  远程URL: {remote_url}[/dim]")
        result.steps_completed.append("已有Gitee远程")
        result.gitee_url = remote_url
        gitee_ssh_url = remote_url
    else:
        console.print("[yellow]○ 未关联Gitee远程仓库[/yellow]")
        
        # 步骤3: 检查Gitee仓库是否存在
        console.print(f"[cyan]→ 检查Gitee仓库是否存在...[/cyan]")
        
        if dry_run:
            console.print("[dim]  [DRY RUN] 跳过API调用[/dim]")
            gitee_ssh_url = f"git@gitee.com:{gitee_client.username}/{repo_name}.git"
        else:
            exists, gitee_ssh_url, error = gitee_client.check_repository_exists(repo_name)
            
            if error:
                result.error_message = f"检查仓库失败: {error}"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result
            
            if exists:
                console.print(f"[green]✓ Gitee仓库已存在[/green]")
                result.steps_completed.append("仓库已存在")
            else:
                # 步骤4: 创建Gitee仓库
                console.print(f"[yellow]○ Gitee仓库不存在，开始创建...[/yellow]")
                
                description = config['repository'].get('default_description', '')
                private = config['repository'].get('private', True)
                
                success, gitee_ssh_url, error = gitee_client.create_repository(
                    repo_name=repo_name,
                    description=description,
                    private=private,
                    auto_init=False
                )
                
                if not success:
                    result.error_message = f"创建仓库失败: {error}"
                    console.print(f"[red]✗ {result.error_message}[/red]")
                    return result
                
                console.print(f"[green]✓ 成功创建Gitee仓库[/green]")
                result.steps_completed.append("创建仓库")
        
        result.gitee_url = gitee_ssh_url
        console.print(f"[dim]  仓库URL: {gitee_ssh_url}[/dim]")
        
        # 步骤5: 关联远程仓库
        console.print(f"[cyan]→ 关联远程仓库...[/cyan]")
        
        if dry_run:
            console.print("[dim]  [DRY RUN] 跳过添加远程[/dim]")
        else:
            success, error = add_remote(repo_path, gitee_ssh_url, remote_name)
            
            if not success:
                result.error_message = f"关联远程仓库失败: {error}"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result
        
        console.print(f"[green]✓ 成功关联远程仓库[/green]")
        result.steps_completed.append("关联远程")
    
    # 步骤6: 检查并提交未提交的变更
    has_changes, changed_files = has_uncommitted_changes(repo_path)
    
    if has_changes:
        console.print(f"[yellow]○ 检测到未提交的变更 ({len(changed_files)}个文件)[/yellow]")
        
        if dry_run:
            console.print("[dim]  [DRY RUN] 跳过提交[/dim]")
        else:
            commit_message = config['git'].get('commit_message', 'backup:备份代码')
            success, error = commit_all_changes(repo_path, commit_message)
            
            if not success:
                result.error_message = f"提交变更失败: {error}"
                console.print(f"[red]✗ {result.error_message}[/red]")
                return result
            
            console.print(f"[green]✓ 成功提交变更[/green]")
            result.steps_completed.append("提交变更")
    else:
        console.print("[dim]  没有未提交的变更[/dim]")
    
    # 步骤7: 推送到Gitee
    console.print(f"[cyan]→ 推送到Gitee...[/cyan]")
    
    if dry_run:
        console.print("[dim]  [DRY RUN] 跳过推送[/dim]")
    else:
        success, error = push_to_remote(
            repo_path,
            remote_name=remote_name,
            branch=current_branch or 'master',
            set_upstream=True
        )
        
        if not success:
            result.error_message = f"推送失败: {error}"
            console.print(f"[red]✗ {result.error_message}[/red]")
            return result
    
    console.print(f"[green]✓ 成功推送到Gitee[/green]")
    result.steps_completed.append("推送到远程")
    
    result.success = True
    return result


def load_directories_from_file(file_path: Path) -> List[Path]:
    """
    从文件加载目录列表
    
    Args:
        file_path: 文件路径
        
    Returns:
        目录路径列表
    """
    directories = []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    path = Path(line)
                    if path.exists() and path.is_dir():
                        directories.append(path.resolve())
                    else:
                        console.print(f"[yellow]警告: 跳过无效路径: {line}[/yellow]")
    except Exception as e:
        console.print(f"[red]读取文件失败: {e}[/red]")
    
    return directories


def print_summary(results: List[SyncResult]):
    """
    打印同步结果摘要
    
    Args:
        results: 同步结果列表
    """
    console.print("\n" + "=" * 80)
    console.print("\n[bold]同步完成！统计信息：[/bold]\n")
    
    successful = [r for r in results if r.success]
    skipped = [r for r in results if r.skipped]
    failed = [r for r in results if not r.success and not r.skipped]
    
    # 创建统计表格
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("状态", style="cyan", width=12)
    table.add_column("数量", justify="right", style="green")
    
    table.add_row("总计", str(len(results)))
    table.add_row("成功", f"[green]{len(successful)}[/green]")
    table.add_row("跳过", f"[yellow]{len(skipped)}[/yellow]")
    table.add_row("失败", f"[red]{len(failed)}[/red]")
    
    console.print(table)
    
    # 成功的仓库
    if successful:
        console.print("\n[bold green]✓ 成功同步的仓库:[/bold green]")
        for result in successful:
            console.print(f"  • {result.repo_path.name}")
            console.print(f"    [dim]{result.gitee_url}[/dim]")
    
    # 跳过的仓库
    if skipped:
        console.print("\n[bold yellow]○ 跳过的仓库:[/bold yellow]")
        for result in skipped:
            console.print(f"  • {result.repo_path.name} - {result.error_message}")
    
    # 失败的仓库
    if failed:
        console.print("\n[bold red]✗ 失败的仓库:[/bold red]")
        for result in failed:
            console.print(f"  • {result.repo_path.name}")
            console.print(f"    [red]{result.error_message}[/red]")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='自动同步本地Git仓库到Gitee',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s E:\\projects\\repo1 E:\\projects\\repo2    # 同步指定目录
  %(prog)s --from-file directories.txt              # 从文件读取目录列表
  %(prog)s --dry-run E:\\projects\\repo1             # 空运行模式
        """
    )
    
    parser.add_argument(
        'directories',
        nargs='*',
        help='要同步的仓库目录路径'
    )
    
    parser.add_argument(
        '-f', '--from-file',
        type=Path,
        metavar='FILE',
        help='从文件读取目录列表（每行一个路径）'
    )
    
    parser.add_argument(
        '-c', '--config',
        type=Path,
        default=Path('config.yaml'),
        metavar='FILE',
        help='配置文件路径 (默认: config.yaml)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='空运行模式，不实际执行操作'
    )
    
    parser.add_argument(
        '--env-file',
        type=Path,
        default=Path('.env'),
        metavar='FILE',
        help='环境变量文件路径 (默认: .env)'
    )
    
    args = parser.parse_args()
    
    # 加载环境变量
    if args.env_file.exists():
        load_dotenv(args.env_file)
    else:
        console.print(f"[yellow]警告: 未找到环境变量文件: {args.env_file}[/yellow]")
        console.print("[yellow]将尝试从系统环境变量读取配置[/yellow]\n")
    
    # 获取Gitee凭证
    access_token = os.getenv('GITEE_ACCESS_TOKEN')
    username = os.getenv('GITEE_USERNAME')
    organization = os.getenv('GITEE_ORGANIZATION')  # 可选：组织名称
    
    if not access_token or not username:
        console.print("[red]错误: 未设置Gitee凭证[/red]")
        console.print("请在.env文件中设置:")
        console.print("  GITEE_ACCESS_TOKEN=你的访问令牌")
        console.print("  GITEE_USERNAME=你的用户名")
        console.print("  GITEE_ORGANIZATION=组织名称（可选，创建组织仓库时需要）")
        return 1
    
    # 加载配置
    config = load_config(args.config if args.config.exists() else None)
    
    # 获取目录列表
    directories = []
    
    if args.from_file:
        directories.extend(load_directories_from_file(args.from_file))
    
    if args.directories:
        for dir_str in args.directories:
            path = Path(dir_str).resolve()
            if path.exists() and path.is_dir():
                directories.append(path)
            else:
                console.print(f"[yellow]警告: 跳过无效路径: {dir_str}[/yellow]")
    
    if not directories:
        console.print("[red]错误: 没有指定要同步的目录[/red]")
        parser.print_help()
        return 1
    
    # 打印配置信息
    info_text = (
        f"[bold]Gitee仓库同步工具[/bold]\n\n"
        f"用户名: {username}\n"
    )
    
    if organization:
        info_text += f"组织: {organization}\n"
    
    info_text += (
        f"仓库数量: {len(directories)}\n"
        f"模式: {'[yellow]空运行[/yellow]' if args.dry_run else '[green]正常[/green]'}"
    )
    
    console.print(Panel.fit(info_text, border_style="cyan"))
    
    # 创建Gitee客户端
    gitee_client = GiteeAPIClient(access_token, username, organization)
    
    # 验证token
    console.print("\n[cyan]验证Gitee访问令牌...[/cyan]")
    success, user_data, error = gitee_client.get_user_info()
    
    if not success:
        console.print(f"[red]✗ Token验证失败: {error}[/red]")
        return 1
    
    console.print(f"[green]✓ Token验证成功[/green]")
    console.print(f"[dim]  用户: {user_data.get('name', username)}[/dim]")
    
    # 同步所有仓库
    results = []
    
    for repo_path in directories:
        result = sync_repository(repo_path, gitee_client, config, args.dry_run)
        results.append(result)
    
    # 打印摘要
    print_summary(results)
    
    # 返回状态码
    failed_count = len([r for r in results if not r.success and not r.skipped])
    return 1 if failed_count > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
