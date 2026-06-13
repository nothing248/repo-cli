"""
Gitee API 客户端封装模块

提供与 Gitee API 交互的功能，包括：
- 检查仓库是否存在
- 创建新仓库
- 错误处理和速率限制处理
"""

import time
from typing import Any

import requests
from requests.exceptions import RequestException

from repo_cli.core.platform import PlatformClient, register_platform


@register_platform("gitee")
class GiteeAPIClient(PlatformClient):
    """Gitee API 客户端"""

    BASE_URL = "https://gitee.com/api/v5"

    def __init__(
        self,
        access_token: str,
        username: str,
        organization: str | None = None,
    ):
        """
        初始化 Gitee API 客户端。

        Args:
            access_token: Gitee 个人访问令牌
            username: Gitee 用户名
            organization: Gitee 组织名称（可选，用于创建组织仓库）
        """
        super().__init__(access_token, username, organization)
        self.session = requests.Session()
        self.session.headers.update(
            {
                "Content-Type": "application/json",
            }
        )

    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        json_data: dict[str, Any] | None = None,
        max_retries: int = 3,
    ) -> tuple[bool, dict[str, Any] | None, str | None]:
        """
        发送 HTTP 请求到 Gitee API。

        Args:
            method: HTTP 方法 (GET, POST 等)
            endpoint: API 端点
            params: URL 参数
            json_data: JSON 请求体
            max_retries: 最大重试次数

        Returns:
            ``(成功标志, 响应数据, 错误信息)``
        """
        url = f"{self.BASE_URL}/{endpoint}"

        if params is None:
            params = {}
        params["access_token"] = self.access_token

        for attempt in range(max_retries):
            try:
                response = self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    json=json_data,
                    timeout=30,
                )

                # 处理速率限制
                if response.status_code == 429:
                    retry_after = int(
                        response.headers.get("Retry-After", 60)
                    )
                    if attempt < max_retries - 1:
                        time.sleep(retry_after)
                        continue
                    return (
                        False,
                        None,
                        f"API速率限制：请等待{retry_after}秒后重试",
                    )

                # 成功响应
                if response.status_code in [200, 201, 204]:
                    if response.status_code == 204 or not response.content:
                        return True, {}, None
                    return True, response.json(), None

                # 错误响应
                try:
                    error_data = response.json()
                    error_msg = error_data.get("message", response.text)
                except Exception:
                    error_msg = response.text

                return (
                    False,
                    None,
                    f"API错误 ({response.status_code}): {error_msg}",
                )

            except RequestException as e:
                if attempt < max_retries - 1:
                    time.sleep(2**attempt)  # 指数退避
                    continue
                return False, None, f"网络请求失败: {e!s}"

        return False, None, "达到最大重试次数"

    def check_repository_exists(
        self, repo_name: str
    ) -> tuple[bool, str | None, str | None]:
        """
        检查仓库是否存在。

        Args:
            repo_name: 仓库名称

        Returns:
            ``(是否存在, 仓库SSH URL, 错误信息)``
        """
        owner = self.organization if self.organization else self.username
        endpoint = f"repos/{owner}/{repo_name}"
        success, data, error = self._make_request("GET", endpoint)

        if success and data:
            ssh_url = data.get("ssh_url")
            return True, ssh_url, None
        elif error and "404" in error:
            return False, None, None
        else:
            return False, None, error

    def create_repository(
        self,
        repo_name: str,
        description: str = "",
        private: bool = True,
        auto_init: bool = False,
        owner_type: str = "user",
        owner_name: str | None = None,
        organization: str | None = None,
    ) -> tuple[bool, str | None, str | None]:
        """
        创建新仓库（个人或组织）。

        Args:
            repo_name: 仓库名称
            description: 仓库描述
            private: 是否为私有仓库
            auto_init: 是否自动初始化
            owner_type: 所有者类型 ("user" 或 "org")
            owner_name: 所有者标识 (用户名或组织名)
            organization: 兼容旧版本，组织名称（覆盖默认组织）

        Returns:
            ``(是否成功, 仓库SSH URL, 错误信息)``
        """
        if organization:
            owner_type = "org"
            owner_name = organization

        if owner_type == "org" and owner_name:
            endpoint = f"orgs/{owner_name}/repos"
        elif owner_type == "org" and self.organization:
            endpoint = f"orgs/{self.organization}/repos"
        else:
            endpoint = "user/repos"

        payload = {
            "name": repo_name,
            "description": description,
            "private": private,
            "auto_init": auto_init,
        }

        success, data, error = self._make_request(
            "POST", endpoint, json_data=payload
        )

        if success and data:
            ssh_url = data.get("ssh_url")
            return True, ssh_url, None
        else:
            return False, None, error

    def get_user_info(
        self,
    ) -> tuple[bool, dict[str, Any] | None, str | None]:
        """
        获取用户信息（用于验证 token）。

        Returns:
            ``(是否成功, 用户数据, 错误信息)``
        """
        return self._make_request("GET", "user")

    def get_repositories(
        self, owner: str, owner_type: str = "org"
    ) -> tuple[bool, list[dict] | None, str | None]:
        """
        分页获取指定用户或组织下的所有仓库。

        Returns:
            (是否成功, 仓库列表, 错误信息)
        """
        repos: list[dict] = []
        page = 1
        per_page = 100

        # 根据空间类型和 owner 判断 endpoint
        if owner_type == "user":
            if owner.lower() == self.username.lower():
                endpoint = "user/repos"
            else:
                endpoint = f"users/{owner}/repos"
        else:
            endpoint = f"orgs/{owner}/repos"

        while True:
            success, result, error = self._make_request(
                "GET",
                endpoint,
                params={
                    "page": page,
                    "per_page": per_page,
                    "type": "all",
                },
            )
            if not success:
                return False, None, error

            if not result or not isinstance(result, list):
                break

            repos.extend(result)
            if len(result) < per_page:
                break
            page += 1

        # 基于 path 进行去重，防止 Gitee API 在 type=all 等情况下重复返回相同的仓库
        seen_paths = set()
        unique_repos = []
        for repo in repos:
            path = repo.get("path")
            if path and path not in seen_paths:
                seen_paths.add(path)
                unique_repos.append(repo)

        return True, unique_repos, None

    def get_organization_repositories(
        self, org_name: str
    ) -> tuple[bool, list[dict] | None, str | None]:
        """
        分页获取组织下的所有仓库（向后兼容）。
        """
        return self.get_repositories(org_name, "org")

    def delete_repository(
        self, owner: str, repo_name: str
    ) -> tuple[bool, str | None]:
        """
        删除仓库。

        Returns:
            (是否成功, 错误信息)
        """
        endpoint = f"repos/{owner}/{repo_name}"
        success, _, error = self._make_request("DELETE", endpoint)
        return success, error

    def get_auth_clone_url(self, owner: str, repo_name: str) -> str:
        """
        获取带认证凭证的 Git 仓库 URL，用于 Git 镜像克隆与推送。
        """
        return f"https://oauth2:{self.access_token}@gitee.com/{owner}/{repo_name}.git"
