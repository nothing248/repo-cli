#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Git操作辅助模块

提供Git操作的封装函数，包括：
- 检查未提交的变更
- 创建提交
- 管理远程仓库
- 推送到远程
- 检查仓库状态
"""

import subprocess
from pathlib import Path
from typing import List, Optional, Tuple


class GitOperationError(Exception):
    """Git操作错误"""
    pass


def run_git_command(
    repo_path: Path,
    command: List[str],
    check: bool = True
) -> Tuple[bool, str, str]:
    """
    在指定仓库中运行Git命令
    
    Args:
        repo_path: 仓库路径
        command: Git命令列表（不包含'git'）
        check: 是否检查返回码
        
    Returns:
        (是否成功, 标准输出, 标准错误)
    """
    try:
        result = subprocess.run(
            ['git'] + command,
            cwd=repo_path,
            capture_output=True,
            text=True,
            encoding='utf-8',
            errors='replace'
        )
        
        success = result.returncode == 0
        return success, result.stdout.strip(), result.stderr.strip()
        
    except Exception as e:
        return False, "", str(e)


def is_git_repository(repo_path: Path) -> bool:
    """
    检查路径是否是Git仓库
    
    Args:
        repo_path: 要检查的路径
        
    Returns:
        是否是Git仓库
    """
    git_dir = repo_path / '.git'
    return git_dir.exists() and git_dir.is_dir()


def get_remote_url(repo_path: Path, remote_name: str = 'origin') -> Optional[str]:
    """
    获取远程仓库URL
    
    Args:
        repo_path: 仓库路径
        remote_name: 远程名称
        
    Returns:
        远程URL，如果不存在返回None
    """
    success, stdout, _ = run_git_command(
        repo_path,
        ['remote', 'get-url', remote_name],
        check=False
    )
    
    if success and stdout:
        return stdout
    return None


def has_gitee_remote(repo_path: Path) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    检查是否已配置Gitee远程仓库
    
    Args:
        repo_path: 仓库路径
        
    Returns:
        (是否已配置, 远程URL, 远程名称)
    """
    success, stdout, _ = run_git_command(repo_path, ['remote', '-v'])
    
    if not success:
        return False, None, None
    
    for line in stdout.split('\n'):
        if 'gitee.com' in line and '(push)' in line:
            # 提取远程名称和URL
            parts = line.split()
            if len(parts) >= 2:
                remote_name = parts[0]
                remote_url = parts[1]
                return True, remote_url, remote_name
    
    return False, None, None


def add_remote(repo_path: Path, remote_url: str, remote_name: str = 'origin') -> Tuple[bool, str]:
    """
    添加远程仓库
    
    Args:
        repo_path: 仓库路径
        remote_url: 远程仓库URL
        remote_name: 远程名称
        
    Returns:
        (是否成功, 错误信息)
    """
    # 检查远程是否已存在
    existing_url = get_remote_url(repo_path, remote_name)
    
    if existing_url:
        if existing_url == remote_url:
            return True, ""
        else:
            # 更新远程URL
            success, _, stderr = run_git_command(
                repo_path,
                ['remote', 'set-url', remote_name, remote_url]
            )
            return success, stderr
    else:
        # 添加新远程
        success, _, stderr = run_git_command(
            repo_path,
            ['remote', 'add', remote_name, remote_url]
        )
        return success, stderr


def remove_remote(repo_path: Path, remote_name: str) -> Tuple[bool, str]:
    """
    移除远程仓库
    
    Args:
        repo_path: 仓库路径
        remote_name: 远程名称
        
    Returns:
        (是否成功, 错误信息)
    """
    # 检查远程是否存在
    existing_url = get_remote_url(repo_path, remote_name)
    
    if not existing_url:
        return True, ""
    
    success, _, stderr = run_git_command(
        repo_path,
        ['remote', 'remove', remote_name]
    )
    return success, stderr


def has_uncommitted_changes(repo_path: Path) -> Tuple[bool, List[str]]:
    """
    检查是否有未提交的变更
    
    Args:
        repo_path: 仓库路径
        
    Returns:
        (是否有变更, 变更文件列表)
    """
    success, stdout, _ = run_git_command(repo_path, ['status', '--porcelain'])
    
    if not success:
        return False, []
    
    if not stdout:
        return False, []
    
    # 解析变更文件
    changed_files = [line.strip() for line in stdout.split('\n') if line.strip()]
    return True, changed_files


def commit_all_changes(repo_path: Path, message: str) -> Tuple[bool, str]:
    """
    提交所有变更
    
    Args:
        repo_path: 仓库路径
        message: 提交消息
        
    Returns:
        (是否成功, 错误信息)
    """
    # 添加所有文件
    success, _, stderr = run_git_command(repo_path, ['add', '-A'])
    if not success:
        return False, f"添加文件失败: {stderr}"
    
    # 提交
    success, _, stderr = run_git_command(repo_path, ['commit', '-m', message])
    if not success:
        return False, f"提交失败: {stderr}"
    
    return True, ""


def push_to_remote(
    repo_path: Path,
    remote_name: str = 'origin',
    branch: str = 'master',
    set_upstream: bool = True
) -> Tuple[bool, str]:
    """
    推送到远程仓库
    
    Args:
        repo_path: 仓库路径
        remote_name: 远程名称
        branch: 分支名称
        set_upstream: 是否设置上游分支
        
    Returns:
        (是否成功, 错误信息)
    """
    # 获取当前分支
    success, current_branch, _ = run_git_command(repo_path, ['branch', '--show-current'])
    if success and current_branch:
        branch = current_branch
    
    # 构建推送命令
    command = ['push']
    if set_upstream:
        command.extend(['-u', remote_name, branch])
    else:
        command.extend([remote_name, branch])
    
    success, stdout, stderr = run_git_command(repo_path, command)
    
    if not success:
        return False, stderr or stdout
    
    return True, ""


def get_commit_count(repo_path: Path) -> int:
    """
    获取提交数量
    
    Args:
        repo_path: 仓库路径
        
    Returns:
        提交数量
    """
    success, stdout, _ = run_git_command(
        repo_path,
        ['rev-list', '--count', 'HEAD'],
        check=False
    )
    
    if success and stdout.isdigit():
        return int(stdout)
    return 0


def get_current_branch(repo_path: Path) -> Optional[str]:
    """
    获取当前分支名称
    
    Args:
        repo_path: 仓库路径
        
    Returns:
        分支名称，如果获取失败返回None
    """
    success, stdout, _ = run_git_command(repo_path, ['branch', '--show-current'])
    
    if success and stdout:
        return stdout
    return None
