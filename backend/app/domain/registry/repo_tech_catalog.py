"""技术栈词典与命令抽取：给「没有模型」的情况留一手可核验的规则结果。

原则和文章解读一致：规则模式只做**抽取**（README 里出现了哪个技术名、哪条安装命令），
不推断用途、不编造架构；用途描述一律留给模型模式，模型不可用时如实标注。
"""

import re

# (展示名, 别名列表)。别名按「词边界 + 大小写不敏感」匹配，避免 `go` 命中 `google`
TECH_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Python", ("python", "python3")),
    ("TypeScript", ("typescript", "ts")),
    ("JavaScript", ("javascript", "node.js", "nodejs")),
    ("React", ("react", "reactjs")),
    ("Next.js", ("next.js", "nextjs")),
    ("Vue", ("vue", "vue3", "vuejs")),
    ("Svelte", ("svelte", "sveltekit")),
    ("Tailwind CSS", ("tailwind", "tailwindcss")),
    ("FastAPI", ("fastapi",)),
    ("Flask", ("flask",)),
    ("Django", ("django",)),
    ("LangChain", ("langchain",)),
    ("LangGraph", ("langgraph",)),
    ("PyTorch", ("pytorch", "torch")),
    ("TensorFlow", ("tensorflow",)),
    ("Transformers", ("transformers", "huggingface", "hugging face")),
    ("vLLM", ("vllm",)),
    ("Rust", ("rust", "cargo")),
    ("Go", ("golang",)),
    ("Java", ("java", "spring boot")),
    ("C++", ("c++", "cmake")),
    ("Docker", ("docker", "dockerfile")),
    ("Kubernetes", ("kubernetes", "k8s", "helm")),
    ("PostgreSQL", ("postgresql", "postgres", "psql")),
    ("MySQL", ("mysql", "mariadb")),
    ("SQLite", ("sqlite",)),
    ("Redis", ("redis",)),
    ("MongoDB", ("mongodb", "mongo")),
    ("Kafka", ("kafka",)),
    ("RabbitMQ", ("rabbitmq",)),
    ("Milvus / 向量库", ("milvus", "qdrant", "pgvector", "faiss", "chroma")),
    ("Ollama", ("ollama",)),
    ("OpenAI API", ("openai api", "openai compatible")),
    ("WebGPU / WebAssembly", ("webgpu", "webassembly", "wasm")),
    ("Electron", ("electron",)),
    ("Tauri", ("tauri",)),
    ("gRPC", ("grpc",)),
    ("GraphQL", ("graphql",)),
    ("Nginx", ("nginx",)),
)

# 安装 / 起步命令：只在代码块里找，避免从正文句子里断章取义
_COMMAND_PREFIXES = (
    "pip install",
    "pip3 install",
    "uv pip install",
    "uv add",
    "poetry add",
    "npm install",
    "npm i ",
    "pnpm add",
    "pnpm install",
    "yarn add",
    "bun add",
    "npx ",
    "git clone",
    "docker run",
    "docker compose",
    "docker-compose",
    "go install",
    "go get",
    "cargo install",
    "brew install",
    "conda install",
    "make ",
    "ollama run",
    "ollama pull",
    "curl -fsSL",
    "wget ",
)

_FENCE_BLOCK = re.compile(r"```[a-zA-Z0-9 +._-]*\n([\s\S]*?)```")


def detect_tech_mentions(text: str, limit: int = 10) -> list[dict]:
    """README 里出现了哪些技术名（每个技术只报一次，命中次数用于排序）。"""
    haystack = (text or "").lower()
    if not haystack:
        return []
    scored: list[tuple[int, str]] = []
    for display, aliases in TECH_KEYWORDS:
        hits = 0
        for alias in aliases:
            hits += len(re.findall(rf"(?<![\w.]){re.escape(alias)}(?![\w])", haystack))
        if hits:
            scored.append((hits, display))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [{"name": name, "role": "README 提及"} for _, name in scored[:limit]]


def extract_quick_start(text: str, limit: int = 6) -> list[str]:
    """从代码块里抽安装/启动命令，按出现顺序去重；只认白名单前缀。"""
    commands: list[str] = []
    for block in _FENCE_BLOCK.findall(text or ""):
        for raw_line in block.splitlines():
            line = raw_line.strip().lstrip("$ ").strip()
            if not line or len(line) > 140:
                continue
            lowered = line.lower()
            if not any(lowered.startswith(prefix) for prefix in _COMMAND_PREFIXES):
                continue
            if line not in commands:
                commands.append(line)
            if len(commands) >= limit:
                return commands
    return commands
