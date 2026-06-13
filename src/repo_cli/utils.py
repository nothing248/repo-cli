"""
共享工具函数
"""

from pathlib import Path

from rich.console import Console

console = Console()


def load_directories_from_file(file_path: Path) -> list[Path]:
    """
    从文件加载目录列表。

    文件格式：每行一个路径，以 ``#`` 开头的行和空行会被跳过。

    Args:
        file_path: 文件路径

    Returns:
        有效目录路径列表
    """
    directories: list[Path] = []

    try:
        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    path = Path(line)
                    if path.exists() and path.is_dir():
                        directories.append(path.resolve())
                    else:
                        console.print(
                            f"[yellow]警告: 跳过无效路径: {line}[/yellow]"
                        )
    except Exception as e:
        console.print(f"[red]读取文件失败: {e}[/red]")

    return directories


def resolve_directories(
    directories: list[Path] | None = None,
    from_file: Path | None = None,
) -> list[Path]:
    """
    统一收集并去重目录列表。

    Args:
        directories: 命令行直接传入的目录路径
        from_file: 包含目录列表的文件路径

    Returns:
        去重后的有效目录路径列表
    """
    result: list[Path] = []
    seen: set[Path] = set()

    if from_file:
        for p in load_directories_from_file(from_file):
            resolved = p.resolve()
            if resolved not in seen:
                seen.add(resolved)
                result.append(resolved)

    if directories:
        for dir_path in directories:
            resolved = dir_path.resolve()
            if resolved in seen:
                continue
            if resolved.exists() and resolved.is_dir():
                seen.add(resolved)
                result.append(resolved)
            else:
                console.print(
                    f"[yellow]警告: 跳过无效路径: {dir_path}[/yellow]"
                )

    return result
