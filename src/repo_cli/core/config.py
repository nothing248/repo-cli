"""
统一配置管理

支持从 YAML 配置文件和环境变量加载配置，使用深度合并策略。
"""

from pathlib import Path
from typing import Any

import yaml
from rich.console import Console

console = Console()

# 默认配置
DEFAULT_CONFIG: dict[str, Any] = {
    "sync": {
        "username": "",
        "organization": "",
        "auto_create_repo": True,
        "repo_description": "自动同步的仓库",
        "name_suffix": "",
        "commit_message": "backup:备份代码",
        "local_remote_name": "origin",
        "private": True,
    },
    "migrate": {
        "source": "",
        "source_type": "org",
        "target": "",
        "target_type": "org",
        "skip_existing": True,
    },
    "delete": {
        "owner": "",
        "owner_type": "org",
        "force": False,
    },
    "init": {
        "exclude": [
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
        ],
        "max_depth": 2,
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    """
    递归深度合并两个字典。

    ``override`` 中的值会覆盖 ``base`` 中的对应值，
    但嵌套字典会被递归合并而非直接替换。

    Args:
        base: 基础字典（默认值）
        override: 覆盖字典（用户配置）

    Returns:
        合并后的新字典
    """
    merged = base.copy()
    for key, value in override.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    """
    加载并合并配置。

    配置优先级：用户 YAML 配置 > 默认值。
    使用深度合并策略，确保嵌套字典不会被完全替换。

    Args:
        config_path: YAML 配置文件路径，为 None 时仅返回默认配置

    Returns:
        合并后的配置字典
    """
    if config_path and config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                user_config = yaml.safe_load(f)
                if user_config and isinstance(user_config, dict):
                    return _deep_merge(DEFAULT_CONFIG, user_config)
        except Exception as e:
            console.print(f"[yellow]警告: 加载配置文件失败: {e}[/yellow]")

    return DEFAULT_CONFIG.copy()
