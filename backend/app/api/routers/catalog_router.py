"""筛选目录接口：一次返回公司 / 分类 / 来源渠道 / 地区分组，前端筛选器全部由此驱动。"""

from fastapi import APIRouter

from app.api.schemas.common_schemas import CatalogOption
from app.domain.registry.ai_company_catalog import COMPANY_PROFILES, REGION_LABELS
from app.domain.registry.news_category_catalog import list_category_profiles

router = APIRouter(prefix="/catalog", tags=["catalog"])

SOURCE_KIND_OPTIONS: tuple[dict, ...] = (
    {"key": "official_blog", "label": "官方一手", "description": "实验室官方博客 / 公告"},
    {"key": "news_media", "label": "科技媒体", "description": "TechCrunch、The Verge 等"},
    {"key": "interview", "label": "人物访谈", "description": "创始人 / 员工 / 股东访谈与播客"},
    {"key": "research", "label": "研究论文", "description": "论文与技术报告"},
    {"key": "community", "label": "技术社区", "description": "Hacker News 等社区讨论"},
    {"key": "social", "label": "社交平台", "description": "X / 微博等社交渠道"},
)


@router.get("")
def read_catalog() -> dict:
    # 含 OTHER：「其他机构」也是合法筛选项，且图表需要用它的中文名
    companies = [
        {
            "key": profile.key,
            "label": profile.display_name,
            "color": profile.brand_color,
            "group": REGION_LABELS.get(profile.region, profile.region),
            "description": profile.english_name,
        }
        for profile in COMPANY_PROFILES
    ]
    categories = [
        CatalogOption(
            key=profile.key,
            label=profile.label,
            color=profile.color,
            description=profile.description,
        ).model_dump()
        for profile in list_category_profiles()
    ]
    return {
        "companies": companies,
        "categories": categories,
        "source_kinds": list(SOURCE_KIND_OPTIONS),
        "region_groups": list(REGION_LABELS.values()),
    }
