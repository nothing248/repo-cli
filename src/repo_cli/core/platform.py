"""
平台抽象模块

定义了远程托管平台的客户端接口，以支持未来扩展（如 GitHub、GitLab 等）。
"""

import abc
from typing import Any, Type


class PlatformClient(abc.ABC):
    """远程托管平台 API 客户端抽象基类"""

    def __init__(
        self,
        access_token: str,
        username: str,
        organization: str | None = None,
    ):
        self.access_token = access_token
        self.username = username
        self.organization = organization

    @abc.abstractmethod
    def check_repository_exists(
        self, repo_name: str
    ) -> tuple[bool, str | None, str | None]:
        """
        检查仓库是否存在。

        Returns:
            (是否存在, 仓库SSH URL, 错误信息)
        """
        pass

    @abc.abstractmethod
    def create_repository(
        self,
        repo_name: str,
        description: str = "",
        private: bool = True,
        auto_init: bool = False,
        organization: str | None = None,
    ) -> tuple[bool, str | None, str | None]:
        """
        创建新仓库。

        Returns:
            (是否成功, 仓库SSH URL, 错误信息)
        """
        pass

    @abc.abstractmethod
    def get_user_info(
        self,
    ) -> tuple[bool, dict[str, Any] | None, str | None]:
        """
        获取用户信息（用于验证 token）。

        Returns:
            (是否成功, 用户数据, 错误信息)
        """
        pass

    @abc.abstractmethod
    def get_repositories(
        self, owner: str, owner_type: str = "org"
    ) -> tuple[bool, list[dict] | None, str | None]:
        """
        分页获取指定用户或组织下的所有仓库。

        Returns:
            (是否成功, 仓库列表, 错误信息)
        """
        pass

    def get_organization_repositories(
        self, org_name: str
    ) -> tuple[bool, list[dict] | None, str | None]:
        """
        分页获取组织下的所有仓库（向后兼容）。
        """
        return self.get_repositories(org_name, "org")

    @abc.abstractmethod
    def delete_repository(
        self, owner: str, repo_name: str
    ) -> tuple[bool, str | None]:
        """
        删除仓库。

        Returns:
            (是否成功, 错误信息)
        """
        pass

    @abc.abstractmethod
    def get_auth_clone_url(self, owner: str, repo_name: str) -> str:
        """
        获取带认证凭证的 Git 仓库 URL，用于 Git 镜像克隆与推送。
        """
        pass


# 平台配置注册表
# 包含每个平台的默认域名、配置标识等
PLATFORM_DOMAINS = {
    "gitee": "gitee.com",
    "github": "github.com",
}

_PLATFORM_REGISTRY: dict[str, Type[PlatformClient]] = {}


def register_platform(name: str):
    """装饰器，用于注册平台客户端实现类"""
    def decorator(cls: Type[PlatformClient]):
        _PLATFORM_REGISTRY[name.lower()] = cls
        return cls
    return decorator


def get_platform_client(
    platform_name: str,
    access_token: str,
    username: str,
    organization: str | None = None,
) -> PlatformClient:
    """
    平台客户端工厂函数。

    Args:
        platform_name: 平台标识（如 gitee, github）
        access_token: 访问令牌
        username: 用户名
        organization: 组织名

    Returns:
        实现了 PlatformClient 的具体客户端实例
    """
    name_lower = platform_name.lower()
    if name_lower not in _PLATFORM_REGISTRY:
        raise ValueError(
            f"未支持的平台: {platform_name}，当前支持: {list(_PLATFORM_REGISTRY.keys())}"
        )
    
    cls = _PLATFORM_REGISTRY[name_lower]
    return cls(access_token, username, organization)


def get_platform_domain(platform_name: str) -> str:
    """获取平台的域名"""
    return PLATFORM_DOMAINS.get(
        platform_name.lower(), f"{platform_name.lower()}.com"
    )
