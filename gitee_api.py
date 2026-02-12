#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Gitee API 客户端封装模块

提供与Gitee API交互的功能，包括：
- 检查仓库是否存在
- 创建新仓库
- 错误处理和速率限制处理
"""

import time
from typing import Dict, Optional, Tuple
import requests
from requests.exceptions import RequestException


class GiteeAPIError(Exception):
    """Gitee API 错误基类"""
    pass


class GiteeAPIClient:
    """Gitee API 客户端"""
    
    BASE_URL = "https://gitee.com/api/v5"
    
    def __init__(self, access_token: str, username: str, organization: Optional[str] = None):
        """
        初始化Gitee API客户端
        
        Args:
            access_token: Gitee个人访问令牌
            username: Gitee用户名
            organization: Gitee组织名称（可选，如果要创建组织仓库）
        """
        self.access_token = access_token
        self.username = username
        self.organization = organization
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
        })
    
    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None,
        max_retries: int = 3
    ) -> Tuple[bool, Optional[Dict], Optional[str]]:
        """
        发送HTTP请求到Gitee API
        
        Args:
            method: HTTP方法 (GET, POST等)
            endpoint: API端点
            params: URL参数
            json_data: JSON请求体
            max_retries: 最大重试次数
            
        Returns:
            (成功标志, 响应数据, 错误信息)
        """
        url = f"{self.BASE_URL}/{endpoint}"
        
        # 添加access_token到参数
        if params is None:
            params = {}
        params['access_token'] = self.access_token
        
        for attempt in range(max_retries):
            try:
                response = self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    json=json_data,
                    timeout=30
                )
                
                # 处理速率限制
                if response.status_code == 429:
                    retry_after = int(response.headers.get('Retry-After', 60))
                    if attempt < max_retries - 1:
                        time.sleep(retry_after)
                        continue
                    return False, None, f"API速率限制：请等待{retry_after}秒后重试"
                
                # 成功响应
                if response.status_code in [200, 201]:
                    return True, response.json(), None
                
                # 错误响应
                try:
                    error_data = response.json()
                    error_msg = error_data.get('message', response.text)
                except:
                    error_msg = response.text
                
                return False, None, f"API错误 ({response.status_code}): {error_msg}"
                
            except RequestException as e:
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)  # 指数退避
                    continue
                return False, None, f"网络请求失败: {str(e)}"
        
        return False, None, "达到最大重试次数"
    
    def check_repository_exists(self, repo_name: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        检查仓库是否存在
        
        Args:
            repo_name: 仓库名称
            
        Returns:
            (是否存在, 仓库SSH URL, 错误信息)
        """
        # 使用组织或个人账户
        owner = self.organization if self.organization else self.username
        endpoint = f"repos/{owner}/{repo_name}"
        success, data, error = self._make_request('GET', endpoint)
        
        if success and data:
            ssh_url = data.get('ssh_url')
            return True, ssh_url, None
        elif error and "404" in error:
            # 仓库不存在
            return False, None, None
        else:
            return False, None, error
    
    def create_repository(
        self,
        repo_name: str,
        description: str = "",
        private: bool = True,
        auto_init: bool = False
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        创建新仓库（个人或组织）
        
        Args:
            repo_name: 仓库名称
            description: 仓库描述
            private: 是否为私有仓库
            auto_init: 是否自动初始化（创建README）
            
        Returns:
            (是否成功, 仓库SSH URL, 错误信息)
        """
        # 根据是否有组织选择不同的API端点
        if self.organization:
            endpoint = f"orgs/{self.organization}/repos"
        else:
            endpoint = "user/repos"
        
        payload = {
            "name": repo_name,
            "description": description,
            "private": private,
            "auto_init": auto_init,
        }
        
        success, data, error = self._make_request('POST', endpoint, json_data=payload)
        
        if success and data:
            ssh_url = data.get('ssh_url')
            return True, ssh_url, None
        else:
            return False, None, error
    
    def get_user_info(self) -> Tuple[bool, Optional[Dict], Optional[str]]:
        """
        获取用户信息（用于验证token）
        
        Returns:
            (是否成功, 用户数据, 错误信息)
        """
        endpoint = "user"
        return self._make_request('GET', endpoint)
