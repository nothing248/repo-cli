#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
遍历指定目录的所有子目录，检查并初始化Git仓库。

功能：
1. 遍历用户指定目录的所有子目录
2. 判断每个子目录是否是git仓库
3. 如果不是，则创建git仓库并初始化
4. 如果是，则记录路径
5. 输出完整的路径列表
6. 支持排除特定子目录
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Set, Tuple


# 默认排除的目录名称列表
DEFAULT_EXCLUDE_DIRS = {
    '.venv',
    'venv',
    'node_modules',
    '__pycache__',
    '.git',
    '.idea',
    '.vscode',
    'build',
    'dist',
    '.egg-info',
    'bootstrap-5.0.2',
    'blogs',
    'ruoyi-ui',
    ''
}


def is_git_repository(path: Path) -> bool:
    """
    检查指定路径是否是Git仓库。
    
    Args:
        path: 要检查的目录路径
        
    Returns:
        如果是Git仓库返回True，否则返回False
    """
    git_dir = path / '.git'
    return git_dir.exists() and git_dir.is_dir()


def init_git_repository(path: Path) -> bool:
    """
    在指定路径初始化Git仓库。
    
    Args:
        path: 要初始化的目录路径
        
    Returns:
        成功返回True，失败返回False
    """
    try:
        result = subprocess.run(
            ['git', 'init'],
            cwd=path,
            capture_output=True,
            text=True,
            check=True
        )
        print(f"  ✓ 初始化成功: {result.stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"  ✗ 初始化失败: {e.stderr.strip()}")
        return False
    except FileNotFoundError:
        print("  ✗ 错误: 未找到git命令，请确保已安装Git并添加到系统PATH")
        return False


def process_directory(root_path: Path, exclude_dirs: Set[str] = None, max_depth: int = 2) -> Tuple[List[Path], List[Path], List[Path], List[Path]]:
    """
    处理指定目录，检查并初始化Git仓库。支持递归搜索但当父目录是Git仓库时跳过子目录。
    
    Args:
        root_path: 根目录路径
        exclude_dirs: 要排除的目录名称集合
        max_depth: 最大搜索深度（1=仅一级子目录，2=两级子目录）
        
    Returns:
        四个列表的元组：
        - 已存在的Git仓库路径列表
        - 新初始化的Git仓库路径列表
        - 初始化失败的路径列表
        - 被排除的路径列表
    """
    if exclude_dirs is None:
        exclude_dirs = set()
    
    existing_repos = []
    new_repos = []
    failed_repos = []
    excluded_dirs = []
    
    # 检查根目录是否存在
    if not root_path.exists():
        print(f"错误: 目录不存在: {root_path}")
        return existing_repos, new_repos, failed_repos, excluded_dirs
    
    if not root_path.is_dir():
        print(f"错误: 路径不是目录: {root_path}")
        return existing_repos, new_repos, failed_repos, excluded_dirs
    
    print(f"\n开始处理目录: {root_path}")
    print(f"搜索深度: {max_depth} 级\n")
    
    if exclude_dirs:
        print(f"排除目录: {', '.join(sorted(exclude_dirs))}\n")
    
    print("=" * 80)
    
    # 递归处理目录
    def process_level(current_path: Path, depth: int, indent: str = ""):
        """递归处理目录层级"""
        # 获取当前层级的所有子目录
        try:
            all_subdirs = [d for d in current_path.iterdir() if d.is_dir()]
        except PermissionError:
            print(f"{indent}✗ 权限被拒绝: {current_path}")
            return
        
        subdirs = []
        for d in all_subdirs:
            if d.name in exclude_dirs:
                excluded_dirs.append(d)
            else:
                subdirs.append(d)
        
        # 处理当前层级的每个子目录
        for subdir in sorted(subdirs):
            # 显示目录名称（相对于根目录）
            relative_path = subdir.relative_to(root_path)
            print(f"{indent}[{relative_path}]")
            
            if is_git_repository(subdir):
                print(f"{indent}  ℹ 已是Git仓库")
                existing_repos.append(subdir)
                # 如果当前目录已经是Git仓库，不再搜索其子目录
                print(f"{indent}  ⊳ 跳过子目录搜索")
            else:
                # 不是Git仓库，先检查是否有子目录
                has_processable_children = False
                
                if depth < max_depth:
                    # 检查是否有需要处理的子目录
                    try:
                        child_subdirs = [d for d in subdir.iterdir() if d.is_dir() and d.name not in exclude_dirs]
                        if child_subdirs:
                            has_processable_children = True
                    except (PermissionError, OSError):
                        pass
                
                # 如果有子目录需要处理，先处理子目录，不初始化当前目录
                if has_processable_children:
                    print(f"{indent}  → 不是Git仓库，检测到子目录...")
                    print(f"{indent}  ⤷ 搜索子目录...")
                    process_level(subdir, depth + 1, indent + "    ")
                    print(f"{indent}  ⊳ 子目录已处理，跳过当前目录初始化")
                else:
                    # 没有子目录，或已达到最大深度，初始化当前目录
                    print(f"{indent}  → 不是Git仓库，开始初始化...")
                    if init_git_repository(subdir):
                        new_repos.append(subdir)
                    else:
                        failed_repos.append(subdir)
            
            print()
    
    # 从第一级开始处理
    process_level(root_path, 1)
    
    return existing_repos, new_repos, failed_repos, excluded_dirs


def print_summary(existing_repos: List[Path], new_repos: List[Path], failed_repos: List[Path], excluded_dirs: List[Path]):
    """
    打印处理结果摘要。
    
    Args:
        existing_repos: 已存在的Git仓库路径列表
        new_repos: 新初始化的Git仓库路径列表
        failed_repos: 初始化失败的路径列表
        excluded_dirs: 被排除的路径列表
    """
    print("=" * 80)
    print("\n处理完成！统计信息：\n")
    
    total = len(existing_repos) + len(new_repos) + len(failed_repos)
    print(f"总计: {total} 个处理的子目录")
    print(f"  - 已存在的Git仓库: {len(existing_repos)} 个")
    print(f"  - 新初始化的Git仓库: {len(new_repos)} 个")
    print(f"  - 初始化失败: {len(failed_repos)} 个")
    if excluded_dirs:
        print(f"  - 已排除: {len(excluded_dirs)} 个")
    
    # 输出已存在的仓库列表
    if existing_repos:
        print("\n" + "=" * 80)
        print("已存在的Git仓库:")
        print("=" * 80)
        for repo in existing_repos:
            print(f"  {repo}")
    
    # 输出新初始化的仓库列表
    if new_repos:
        print("\n" + "=" * 80)
        print("新初始化的Git仓库:")
        print("=" * 80)
        for repo in new_repos:
            print(f"  {repo}")
    
    # 输出失败的列表
    if failed_repos:
        print("\n" + "=" * 80)
        print("初始化失败的目录:")
        print("=" * 80)
        for repo in failed_repos:
            print(f"  {repo}")
    
    # 输出完整的Git仓库列表
    all_repos = existing_repos + new_repos
    if all_repos:
        print("\n" + "=" * 80)
        print("完整的Git仓库路径列表 (所有成功的仓库):")
        print("=" * 80)
        for repo in sorted(all_repos):
            print(f"  {repo}")


def main():
    """主函数"""
    # 创建命令行参数解析器
    parser = argparse.ArgumentParser(
        description='遍历目录并自动检查/初始化Git仓库',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s E:\\projects                    # 处理指定目录
  %(prog)s E:\\projects --exclude .venv venv  # 排除特定目录
  %(prog)s E:\\projects --no-default-exclude  # 不使用默认排除列表
        """
    )
    
    parser.add_argument(
        'directory',
        nargs='?',
        help='要处理的目标目录路径'
    )
    
    parser.add_argument(
        '-e', '--exclude',
        nargs='+',
        default=[],
        metavar='DIR',
        help='要排除的目录名称（可指定多个）'
    )
    
    parser.add_argument(
        '--no-default-exclude',
        action='store_true',
        help='不使用默认排除列表'
    )
    
    parser.add_argument(
        '--show-default-exclude',
        action='store_true',
        help='显示默认排除列表并退出'
    )
    
    args = parser.parse_args()
    
    # 如果只是查看默认排除列表
    if args.show_default_exclude:
        print("默认排除的目录列表:")
        for dirname in sorted(DEFAULT_EXCLUDE_DIRS):
            print(f"  - {dirname}")
        return 0
    
    # 获取目标目录
    if args.directory:
        target_dir = args.directory
    else:
        print("请输入要处理的目录路径:")
        target_dir = input("> ").strip()
    
    # 移除可能的引号
    target_dir = target_dir.strip('"').strip("'")
    
    # 转换为Path对象
    root_path = Path(target_dir).resolve()
    
    # 构建排除列表
    exclude_dirs = set(args.exclude)
    if not args.no_default_exclude:
        exclude_dirs.update(DEFAULT_EXCLUDE_DIRS)
    
    # 处理目录（默认搜索两级）
    existing_repos, new_repos, failed_repos, excluded_dirs = process_directory(
        root_path, exclude_dirs, max_depth=2
    )
    
    # 打印摘要
    print_summary(existing_repos, new_repos, failed_repos, excluded_dirs)
    
    # 返回状态码
    if failed_repos:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
