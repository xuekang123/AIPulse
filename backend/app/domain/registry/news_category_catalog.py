"""分类目录：分类的中文名、展示色、判定关键词（规则式分类器的依据）。"""

from dataclasses import dataclass, field

from app.domain.enums.news_category import NewsCategory


@dataclass(frozen=True)
class CategoryProfile:
    key: NewsCategory
    label: str
    color: str
    description: str
    keywords: tuple[str, ...] = field(default_factory=tuple)


CATEGORY_PROFILES: tuple[CategoryProfile, ...] = (
    CategoryProfile(
        key=NewsCategory.MODEL_RELEASE,
        label="模型发布",
        color="#7c5cff",
        description="新模型、版本迭代、权重开放与基准成绩",
        keywords=(
            # 不再放公司名/产品名（claude、gemini、llama…），否则任何提到这些名字的稿件
            # 都会被判成「模型发布」，实测占比一度高达 50%
            "new model", "model release", "weights", "benchmark", "sota", "params",
            "版本", "发布", "上线", "模型", "权重", "基准", "评测",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.PRODUCT_LAUNCH,
        label="产品与功能",
        color="#22c55e",
        description="面向用户的产品、Agent 能力、API 与商业化功能",
        keywords=(
            # 去掉 agent / app / 用户 / 产品 这类几乎每篇都出现的泛词，避免「产品与功能」吞掉全部分类
            "feature", "api", "copilot", "plugin", "subscription", "pricing", "enterprise",
            "workflow", "功能", "插件", "订阅", "定价", "推出", "画布", "工作流", "端到端",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.RESEARCH_PAPER,
        label="研究与论文",
        color="#38bdf8",
        description="论文、技术报告、训练方法与评测结果",
        keywords=(
            "paper", "research", "study", "arxiv", "technical report", "论文", "研究",
            "技术报告", "实验", "评测", "scaling law", "reasoning", "alignment",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.FUNDING_BUSINESS,
        label="资本与商业",
        color="#f59e0b",
        description="融资、估值、并购、营收与股东相关动作",
        keywords=(
            "funding", "raise", "raised", "valuation", "valued at", "series", "ipo",
            "acquisition", "acquires", "acquired", "revenue", "investor", "backed",
            "融资", "估值", "轮", "并购", "收购", "营收", "股东", "投资", "上市", "亿元",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.POLICY_SAFETY,
        label="政策与安全",
        color="#ef4444",
        description="监管、合规、版权、安全治理与风险事件",
        keywords=(
            "regulation", "policy", "lawsuit", "court", "safety", "ban", "privacy",
            "监管", "政策", "合规", "诉讼", "安全", "隐私", "版权", "禁令", "治理",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.PEOPLE_INTERVIEW,
        label="人事与访谈",
        color="#ec4899",
        description="高管/研究员/员工访谈、播客、内部信与人事变动",
        keywords=(
            "interview", "podcast", "says", "told", "q&a", "fireside", "memo", "hiring",
            "resign", "joins", "采访", "访谈", "对话", "播客", "内部信", "离职", "加入",
            "员工", "创始人", "cto", "ceo",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.INFRASTRUCTURE,
        label="算力与基建",
        color="#14b8a6",
        description="芯片、数据中心、训练集群与推理成本",
        keywords=(
            "chip", "gpu", "tpu", "h100", "gb200", "data center", "datacenter", "compute",
            "inference cost", "power grid",
            "芯片", "算力", "数据中心", "集群", "推理成本", "英伟达", "台积电", "电力", "能耗",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.OPEN_SOURCE,
        label="开源生态",
        color="#a3e635",
        description="开源模型、框架、社区项目与许可协议",
        keywords=(
            "open source", "open-source", "github", "weights", "community", "license",
            "开源", "社区", "许可", "框架", "仓库", "weight",
        ),
    ),
    CategoryProfile(
        key=NewsCategory.INDUSTRY_VIEW,
        label="行业观察",
        color="#94a3b8",
        description="趋势分析、市场数据、榜单与观点评论",
        keywords=(
            "analysis", "report", "survey", "trend", "market", "forecast", "opinion",
            "分析", "报告", "趋势", "市场", "预测", "观点", "榜单", "排名",
        ),
    ),
)

CATEGORY_BY_KEY: dict[str, CategoryProfile] = {profile.key: profile for profile in CATEGORY_PROFILES}


def get_category_profile(category_key: str) -> CategoryProfile:
    return CATEGORY_BY_KEY.get(category_key, CATEGORY_BY_KEY[NewsCategory.INDUSTRY_VIEW])


def list_category_profiles() -> list[CategoryProfile]:
    return list(CATEGORY_PROFILES)
