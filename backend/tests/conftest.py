"""pytest 公共夹具：给接口契约测试一个可复用、不联网的 TestClient。

测试只跑「接口契约 / 参数校验 / 静态资源兜底」这类不需要抓取的路径，
流水线本身（会真的访问外网 RSS）不进单测，避免 CI 里偶发超时。
"""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.repositories.sqlite_database import initialize_database


@pytest.fixture(scope="session")
def client() -> TestClient:
    # 有些不经过 lifespan 的用例也会读新表（详情页缓存表），这里先确保 schema 齐全
    initialize_database()
    return TestClient(create_app())
