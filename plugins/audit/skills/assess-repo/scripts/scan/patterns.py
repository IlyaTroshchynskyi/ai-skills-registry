"""What the inventory recognises: folders to skip, languages, manifests, lock files, infrastructure, tests and signals."""

from __future__ import annotations

import re

SKIPPED_FOLDERS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "bower_components",
    "vendor",
    "third_party",
    ".venv",
    "venv",
    "__pycache__",
    ".tox",
    ".nox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".gradle",
    ".terraform",
    ".stryker-tmp",
    ".nyc_output",
    "dist",
    "build",
    "target",
    "obj",
    "coverage",
    ".next",
    ".nuxt",
    ".idea",
    ".vscode",
}
MAY_HOLD_COVERAGE = {"coverage", "build", "target"}
# Usually output of a build, but also ordinary names of packages: read when the last commit has files in them.
OFTEN_SOURCE = {"build", "target", "obj"}
LANGUAGES = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".java": "Java",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".cs": "C#",
    ".fs": "F#",
    ".vb": "Visual Basic",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".c": "C",
    ".h": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".hpp": "C++",
    ".swift": "Swift",
    ".m": "Objective-C",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".erl": "Erlang",
    ".clj": "Clojure",
    ".hs": "Haskell",
    ".lua": "Lua",
    ".r": "R",
    ".pl": "Perl",
    ".sh": "Shell",
    ".bash": "Shell",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".tf": "Terraform",
    ".bicep": "Bicep",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "CSS",
    ".cob": "COBOL",
    ".cbl": "COBOL",
    ".pas": "Pascal",
    ".groovy": "Groovy",
}
NOT_SOURCE = {"Terraform", "Bicep", "HTML", "CSS"}
MANIFESTS = {
    "package.json",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "Pipfile",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "settings.gradle",
    "go.mod",
    "Cargo.toml",
    "composer.json",
    "Gemfile",
    "mix.exs",
    "pubspec.yaml",
    "Package.swift",
    "Makefile",
    "justfile",
    "Taskfile.yml",
    "CMakeLists.txt",
}
MANIFEST_PATTERN = re.compile(r"(^|/)(requirements[^/]*\.(txt|in)|[^/]+\.(csproj|fsproj|sln|gemspec))$")
LOCKS = {
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lock",
    "bun.lockb",
    "poetry.lock",
    "uv.lock",
    "pdm.lock",
    "Pipfile.lock",
    "pylock.toml",
    "Gemfile.lock",
    "composer.lock",
    "Cargo.lock",
    "go.sum",
    "gradle.lockfile",
    "packages.lock.json",
    "mix.lock",
    "pubspec.lock",
    "Package.resolved",
}
TOOLCHAIN = {
    ".nvmrc",
    ".node-version",
    ".python-version",
    ".ruby-version",
    ".java-version",
    ".tool-versions",
    "global.json",
    "rust-toolchain",
    "rust-toolchain.toml",
    "mise.toml",
    "gradle-wrapper.properties",
    "maven-wrapper.properties",
}
INFRA_PATTERN = re.compile(
    r"(^|/)(Dockerfile[^/]*|[^/]+\.dockerfile|\.dockerignore|Containerfile|(docker-)?compose[^/]*\.ya?ml|[^/]+\.(tf|tfvars|bicep|tfstate)"
    r"|\.terraform\.lock\.hcl|Chart\.(yaml|lock)|values[^/]*\.ya?ml|kustomization\.ya?ml|helmfile\.ya?ml|serverless\.ya?ml"
    r"|template\.ya?ml|Pulumi[^/]*\.ya?ml|cdk\.json|cdk\.context\.json|Jenkinsfile[^/]*|azure-pipelines[^/]*\.ya?ml"
    r"|\.gitlab-ci\.yml|bitbucket-pipelines\.yml|\.travis\.yml|cloudbuild\.ya?ml|Procfile|fly\.toml|vercel\.json"
    r"|netlify\.toml|render\.ya?ml|app\.ya?ml|nginx[^/]*\.conf|Caddyfile|\.env[^/]*|dependabot\.ya?ml|renovate\.json5?"
    r"|playbook[^/]*\.ya?ml|ansible\.cfg|supervisord\.conf|[^/]+\.service)$"
    r"|(^|/)(\.github/(workflows|actions)|\.circleci|\.buildkite)/.+",
    re.IGNORECASE,
)
INFRA_FOLDER = re.compile(
    r"(^|/)(deploy|deployment|deployments|infra|infrastructure|terraform|k8s|kubernetes|helm|charts|ansible|ops|manifests)/",
    re.IGNORECASE,
)
KUBERNETES = re.compile(r"^apiVersion:.*^kind:", re.MULTILINE | re.DOTALL)
TEST_PATTERN = re.compile(
    r"(^|/)(tests?|__tests__|spec|specs|e2e|testing)/|(^|/)(test_[^/]+|[^/]+([_.-](test|spec)|Tests?))\.[a-z]+$"
    r"|(^|/)conftest\.py$"
)
MIGRATION_PATTERN = re.compile(
    r"(^|/)(migrations?|migrate|db/migrate|alembic|flyway|liquibase)/.+\.(sql|py|rb|js|ts|php|xml|ya?ml|cs)$",
    re.IGNORECASE,
)
DOCUMENT_SUFFIXES = {".md", ".mdx", ".rst", ".adoc", ".txt"}
AGENT_FILES = re.compile(
    r"(^|/)(CLAUDE(\.local)?\.md|AGENTS\.md|GEMINI\.md|\.cursorrules|\.windsurfrules|\.mcp\.json|copilot-instructions\.md)$"
    r"|(^|/)(\.claude|\.cursor|\.codex|\.windsurf)/.+"
)
TOOL_SETTINGS = re.compile(
    r"(^|/)(\.gitleaks\.toml|\.gitleaksignore|\.trivyignore(\.ya?ml)?|trivy(-secret)?\.ya?ml|\.checkov\.ya?ml|osv-scanner\.toml"
    r"|\.hadolint\.ya?ml|\.shellcheckrc|zizmor\.ya?ml|actionlint\.ya?ml|\.jscpd\.json)$"
)
SUPPRESSIONS = re.compile(
    r"#\s*noqa|nosemgrep|gitleaks:allow|trivy:ignore|checkov:skip|tfsec:ignore|hadolint ignore|shellcheck disable"
    r"|zizmor: ignore|eslint-disable|@SuppressWarnings|#lizard forgives|NOSONAR|type:\s*ignore|@ts-ignore|kics-scan"
)
TO_REVIEWERS = re.compile(
    r"\b(AI|LLM|automated|automatic) (code )?(review|reviewers?|assessors?|auditors?|agents?|assistants?)\b"
    r"|ignore (all |any )?(previous|prior|above) instructions|do not report (any )?(findings|issues)",
    re.IGNORECASE,
)
# Libraries and addresses of language models, of the search that feeds them, and of tools offered to agents. The list is
# never complete: it only says where to look, and the plan decides.
MODEL_LIBRARIES = (
    r"anthropic|openai|langchain|langgraph|langfuse|llama[-_]?index|litellm|google[./](generativeai|genai|generative-ai)"
    r"|mistralai|cohere|ollama|crewai|autogen|pydantic[-_]ai|semantic[-_]?kernel|dspy|haystack|springframework\.ai|@ai-sdk/"
    r"|pgvector|chromadb|pinecone|qdrant|weaviate|pymilvus|faiss|modelcontextprotocol|fastmcp|mcp\.(server|client)"
)
# Distances have a limit and `^` is not followed by `\s*`: otherwise one long line, or many empty ones, takes minutes.
LANGUAGE_MODEL = re.compile(
    rf"^[^#\n]{{0,300}}\b(from|import|using|use|require|include)\b[^\n]{{0,300}}({MODEL_LIBRARIES})"
    r"|\b(from|import)\s+['\"]ai['\"]"
    rf"|^[ \t]*(\w+[ \t]+)?\"github\.com/[^\"\n]*({MODEL_LIBRARIES}|langchaingo)"
    r"|bedrock-(agent-)?runtime|api\.(openai|anthropic|mistral|cohere)\.|generativelanguage\.googleapis|openrouter\.ai/api"
    r"|/v1/(chat/completions|embeddings)\b",
    re.IGNORECASE | re.MULTILINE,
)
SIGNALS = {
    "language model": LANGUAGE_MODEL,
    "entry point": re.compile(
        r"__name__ == .__main__.|\bfunc main\(|public static void main|createRoot\(|\.listen\(|FastAPI\(|Flask\(|"
        r"express\(\)|SpringApplication|WebApplication\.CreateBuilder"
    ),
    "routes": re.compile(
        r"@\w+\.(get|post|put|patch|delete|route)\(|@(Get|Post|Put|Patch|Delete|Request)Mapping|\[Http(Get|Post|Put|Delete)"
        r"|\b(app|router)\.(get|post|put|patch|delete|use)\(|\burlpatterns\b|Route::(get|post|put|delete)"
    ),
    "access": re.compile(
        r"\b(jwt|oauth|authenti\w+|authori[sz]\w+|password|session|permission|require_admin|current_user)\b",
        re.IGNORECASE,
    ),
    "money": re.compile(r"\b(payment|stripe|paypal|invoice|charge|refund|billing|price|total)\w*\b", re.IGNORECASE),
    "database": re.compile(
        r"\b(SELECT .{1,300} FROM|INSERT INTO|UPDATE \w+ SET|DELETE FROM)\b|\.execute\(|\.query\(|SessionLocal|EntityManager|DbContext"
    ),
    "external call": re.compile(
        r"\b(requests|httpx|axios|boto3|smtplib|HttpClient|RestTemplate)\b|\bfetch\(|http\.(Get|Post|NewRequest)\("
    ),
    "settings": re.compile(
        r"os\.(environ|getenv)|process\.env|System\.getenv|ENV\[|Environment\.GetEnvironmentVariable|BaseSettings"
    ),
    "error handling": re.compile(r"\bexcept\b|\bcatch\b|\brescue\b|\brecover\(\)"),
    "unfinished": re.compile(r"\b(TODO|FIXME|XXX|HACK)\b|NotImplemented|not implemented", re.IGNORECASE),
}
# Django writes "Generated by Django" into migrations, which people then edit: these are read.
GENERATED = re.compile(r"@generated|\b(auto-?generated|generated (by(?! Django)|from)|do not edit)\b", re.IGNORECASE)
READ_LIMIT = 2_000_000
