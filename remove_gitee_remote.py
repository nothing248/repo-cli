#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
批量移除本地仓库中的Gitee关联远程仓库
"""

import argparse
import sys
from pathlib import Path
from rich.console import Console
from rich.table import Table

from git_operations import (
    is_git_repository,
    has_gitee_remote,
    remove_remote
)

console = Console()

def process_repository(repo_path: Path, dry_run: bool = False) -> dict:
    result = {
        'repo_path': repo_path,
        'success': False,
        'skipped': False,
        'message': ""
    }
    
    console.print(f"\n[bold cyan]处理仓库: {repo_path.name}[/bold cyan]")
    
    if not is_git_repository(repo_path):
        result['message'] = "不是Git仓库"
        result['skipped'] = True
        console.print(f"[yellow]○ {result['message']}[/yellow]")
        return result
        
    has_remote, remote_url, remote_name = has_gitee_remote(repo_path)
    if not has_remote:
        result['message'] = "未关联Gitee远程仓库"
        result['skipped'] = True
        console.print(f"[yellow]○ {result['message']}[/yellow]")
        return result
        
    console.print(f"[green]发现Gitee远程仓库:[/green] {remote_name} -> {remote_url}")
    
    if dry_run:
        result['message'] = "[DRY RUN] 跳过移除"
        result['success'] = True
        console.print(f"[dim]  {result['message']}[/dim]")
        return result
        
    success, error = remove_remote(repo_path, remote_name)
    if success:
        result['success'] = True
        result['message'] = f"已成功移除远程: {remote_name}"
        console.print(f"[green]✓ {result['message']}[/green]")
    else:
        result['message'] = f"移除失败: {error}"
        console.print(f"[red]✗ {result['message']}[/red]")
        
    return result

def load_directories_from_file(file_path: Path) -> list:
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

def main():
    parser = argparse.ArgumentParser(description='批量移除本地Git仓库的Gitee关联')
    parser.add_argument('directories', nargs='*', help='要处理的仓库目录路径')
    parser.add_argument('-f', '--from-file', type=Path, metavar='FILE', help='从文件读取目录列表')
    parser.add_argument('--dry-run', action='store_true', help='空运行模式，不实际执行操作')
    args = parser.parse_args()
    
    directories = []
    if args.from_file:
        directories.extend(load_directories_from_file(args.from_file))
    if args.directories:
        for dir_str in args.directories:
            path = Path(dir_str).resolve()
            if path.exists() and path.is_dir():
                directories.append(path)
                
    if not directories:
        console.print("[red]错误: 没有指定要处理的目录[/red]")
        parser.print_help()
        return 1
        
    console.print(f"[bold]将处理 {len(directories)} 个仓库[/bold]")
    if args.dry_run:
        console.print("[yellow]空运行模式 (DRY RUN)[/yellow]")
        
    results = []
    for repo_path in directories:
        results.append(process_repository(repo_path, args.dry_run))
        
    console.print("\n" + "=" * 60)
    console.print("[bold]执行结果统计[/bold]")
    
    successful = [r for r in results if r['success'] and not r['skipped']]
    skipped = [r for r in results if r['skipped']]
    failed = [r for r in results if not r['success'] and not r['skipped']]
    
    table = Table(show_header=True)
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
            console.print(f"  • {r['repo_path'].name}: {r['message']}")
            
    return 1 if failed else 0

if __name__ == '__main__':
    sys.exit(main())
