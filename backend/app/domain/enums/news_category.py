"""新闻分类枚举：分类维度覆盖「模型/产品/研究/资本/政策/人事访谈/算力/开源/观点」。"""

from enum import StrEnum


class NewsCategory(StrEnum):
    MODEL_RELEASE = "model_release"
    PRODUCT_LAUNCH = "product_launch"
    RESEARCH_PAPER = "research_paper"
    FUNDING_BUSINESS = "funding_business"
    POLICY_SAFETY = "policy_safety"
    PEOPLE_INTERVIEW = "people_interview"
    INFRASTRUCTURE = "infrastructure"
    OPEN_SOURCE = "open_source"
    INDUSTRY_VIEW = "industry_view"
