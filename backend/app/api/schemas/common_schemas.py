"""通用响应模型：筛选目录项与简单消息。"""

from pydantic import BaseModel


class CatalogOption(BaseModel):
    key: str
    label: str
    color: str = "#8b8b8b"
    description: str = ""
    group: str = ""
    extra: dict = {}


class ApiMessage(BaseModel):
    message: str
