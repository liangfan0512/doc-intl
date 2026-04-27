#!/usr/bin/env python3
"""
translate.py — CRM 文档中英翻译管线

将中文 Markdown 文档翻译为英文，支持术语强制、风格规则注入和引擎切换。

用法:
    python scripts/translate.py <input.md> [--output <output.md>] [--engine <engine>] [--dry-run]

示例:
    python scripts/translate.py docs/zh/service/field-service/create-work-order.md
    python scripts/translate.py docs/zh/service/field-service/create-work-order.md --engine mock --dry-run
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Error: pyyaml is required. Run: pip install pyyaml", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent
CONFIG_PATH = SCRIPT_DIR / "config.yaml"


def load_config() -> dict:
    """Load pipeline configuration from config.yaml."""
    if not CONFIG_PATH.exists():
        print(f"Error: Config file not found: {CONFIG_PATH}", file=sys.stderr)
        sys.exit(1)
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_glossary(config: dict) -> list[dict]:
    """Load the CRM bilingual terminology glossary."""
    glossary_path = PROJECT_ROOT / config["terminology"]["glossary_path"]
    if not glossary_path.exists():
        print(f"Error: Glossary not found: {glossary_path}", file=sys.stderr)
        sys.exit(1)
    with open(glossary_path, encoding="utf-8") as f:
        return json.load(f)


def load_style_rules(config: dict) -> str:
    """Load the English style rules."""
    rules_path = PROJECT_ROOT / config["style"]["rules_path"]
    if not rules_path.exists():
        return ""
    return rules_path.read_text(encoding="utf-8")


def load_system_prompt() -> str:
    """Load the system prompt for the LLM."""
    prompt_path = SCRIPT_DIR / "prompts" / "system-prompt.md"
    if not prompt_path.exists():
        return ""
    return prompt_path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Frontmatter parsing
# ---------------------------------------------------------------------------

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def split_frontmatter(content: str) -> tuple[dict | None, str]:
    """Split Markdown content into frontmatter dict and body."""
    match = FRONTMATTER_RE.match(content)
    if not match:
        return None, content
    raw_yaml = match.group(1)
    body = content[match.end():]
    try:
        fm = yaml.safe_load(raw_yaml)
    except yaml.YAMLError:
        return None, content
    return fm, body


def render_frontmatter(fm: dict) -> str:
    """Render frontmatter dict back to YAML block."""
    lines = ["---"]
    for key, value in fm.items():
        if isinstance(value, str):
            lines.append(f'{key}: "{value}"')
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Terminology injection
# ---------------------------------------------------------------------------

def build_glossary_prompt(glossary: list[dict]) -> str:
    """Build a terminology section for the LLM prompt."""
    lines = ["## Terminology Glossary (MANDATORY — use these exact translations)", ""]
    lines.append("| Chinese | English | Notes |")
    lines.append("|---------|---------|-------|")
    for term in glossary:
        prohibited = "; ".join(term.get("prohibited", []))
        notes = f"Prohibited: {prohibited}" if prohibited else ""
        lines.append(f"| {term['zh_term']} | {term['en_term']} | {notes} |")
    return "\n".join(lines)


def filter_relevant_terms(glossary: list[dict], content: str) -> list[dict]:
    """Filter glossary to only terms that appear in the source content."""
    relevant = []
    for term in glossary:
        if term["zh_term"] in content:
            relevant.append(term)
    return relevant


# ---------------------------------------------------------------------------
# Risk classification
# ---------------------------------------------------------------------------

def classify_risk(fm: dict | None, config: dict) -> str:
    """Classify content risk level based on document type."""
    if fm is None:
        return "medium"
    doc_type = fm.get("type", "task")
    risk_levels = config.get("risk_levels", {})
    for level, types in risk_levels.items():
        if doc_type in types:
            return level
    return "medium"


# ---------------------------------------------------------------------------
# Translation engines
# ---------------------------------------------------------------------------

def translate_mock(content: str, glossary: list[dict], fm: dict | None) -> str:
    """Mock translation engine — applies term substitution for testing."""
    translated = content

    # Sort terms by length (longest first) to avoid partial replacements
    relevant = filter_relevant_terms(glossary, content)
    relevant.sort(key=lambda t: len(t["zh_term"]), reverse=True)

    for term in relevant:
        translated = translated.replace(term["zh_term"], term["en_term"])

    # Translate common Chinese structural phrases
    zh_to_en = {
        "如何": "How to ",
        "前置条件": "Prerequisites",
        "操作步骤": "Steps",
        "预期结果": "Expected result",
        "故障排除": "Troubleshooting",
        "问题": "Issue",
        "可能原因": "Possible cause",
        "解决方案": "Solution",
        "概述": "Overview",
        "核心概念": "Key concepts",
        "工作原理": "How it works",
        "相关主题": "Related topics",
        "字段说明": "Field reference",
        "取值说明": "Value descriptions",
        "相关操作": "Related tasks",
        "学习目标": "Learning objectives",
        "场景描述": "Scenario",
        "引导式步骤": "Guided steps",
        "小结": "Summary",
        "下一步": "Next steps",
        "其他创建方式": "Other creation methods",
        "方式一": "Method 1",
        "方式二": "Method 2",
        "方式三": "Method 3",
        "方式四": "Method 4",
        "你拥有": "You have ",
        "你需要": "You need to ",
        "请确认": "Make sure ",
        "如果需要": "If you need to ",
        "系统管理员已为": "The system administrator has ",
        "点击": "Click ",
        "选择": "Select ",
        "填写": "Enter ",
        "进入": "Go to ",
        "在左侧导航栏中": "In the left navigation bar",
        "点击页面右上角的": "Click ",
        "根据需要": "As needed",
        "完成": "to complete",
        "按钮": "button",
        "页面": "page",
        "模块": "Module",
        "功能": "feature",
        "设置": "Settings",
        "配置": "Configure",
        "启用": "Enable",
        "当前": "current",
        "联系": "Contact",
        "确认": "Confirm",
        "检查": "Check",
        "添加": "Add",
    }

    for zh, en in zh_to_en.items():
        translated = translated.replace(zh, en)

    # Update frontmatter
    if fm:
        fm["lang"] = "en"
        if "title" in fm:
            title = fm["title"]
            for term in relevant:
                title = title.replace(term["zh_term"], term["en_term"])
            for zh, en in zh_to_en.items():
                title = title.replace(zh, en)
            fm["title"] = title

    return translated


def translate_openai(content: str, system_prompt: str, glossary_prompt: str,
                     style_rules: str, config: dict) -> str:
    """Translate using OpenAI API."""
    try:
        import openai
    except ImportError:
        print("Error: openai package required. Run: pip install openai", file=sys.stderr)
        sys.exit(1)

    api_key = os.environ.get(config["openai"]["api_key_env"])
    if not api_key:
        print(f"Error: Set {config['openai']['api_key_env']} environment variable", file=sys.stderr)
        sys.exit(1)

    client = openai.OpenAI(api_key=api_key)
    full_system = f"{system_prompt}\n\n{style_rules}\n\n{glossary_prompt}"

    response = client.chat.completions.create(
        model=config["openai"]["model"],
        temperature=config["openai"]["temperature"],
        max_tokens=config["openai"]["max_tokens"],
        messages=[
            {"role": "system", "content": full_system},
            {"role": "user", "content": f"Translate the following Chinese Markdown document to English:\n\n{content}"},
        ],
    )
    return response.choices[0].message.content


def translate_anthropic(content: str, system_prompt: str, glossary_prompt: str,
                        style_rules: str, config: dict) -> str:
    """Translate using Anthropic API."""
    try:
        import anthropic
    except ImportError:
        print("Error: anthropic package required. Run: pip install anthropic", file=sys.stderr)
        sys.exit(1)

    api_key = os.environ.get(config["anthropic"]["api_key_env"])
    if not api_key:
        print(f"Error: Set {config['anthropic']['api_key_env']} environment variable", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)
    full_system = f"{system_prompt}\n\n{style_rules}\n\n{glossary_prompt}"

    response = client.messages.create(
        model=config["anthropic"]["model"],
        max_tokens=config["anthropic"]["max_tokens"],
        system=full_system,
        messages=[
            {"role": "user", "content": f"Translate the following Chinese Markdown document to English:\n\n{content}"},
        ],
    )
    return response.content[0].text


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def compute_output_path(input_path: Path, config: dict) -> Path:
    """Compute the English output path mirroring the zh directory structure."""
    input_str = str(input_path)
    if "/zh/" in input_str:
        return Path(input_str.replace("/zh/", "/en/"))
    # Fallback: put in docs/en/ with same filename
    return PROJECT_ROOT / config["output"]["base_dir"] / input_path.name


def translate_document(input_path: Path, output_path: Path | None,
                       engine: str | None, dry_run: bool) -> dict:
    """Main translation pipeline."""
    config = load_config()
    engine = engine or config.get("engine", "mock")

    # Load resources
    glossary = load_glossary(config)
    style_rules = load_style_rules(config)
    system_prompt = load_system_prompt()

    # Read source document
    content = input_path.read_text(encoding="utf-8")
    fm, body = split_frontmatter(content)

    # Filter relevant terms
    relevant_terms = filter_relevant_terms(glossary, content)
    glossary_prompt = build_glossary_prompt(relevant_terms)

    # Classify risk
    risk = classify_risk(fm, config)

    # Translate
    if engine == "mock":
        translated_body = translate_mock(body, glossary, fm)
    elif engine == "openai":
        translated_body = translate_openai(content, system_prompt, glossary_prompt, style_rules, config)
        # For real engines, the full document is returned; parse frontmatter again
        fm_new, translated_body = split_frontmatter(translated_body)
        if fm_new:
            fm = fm_new
    elif engine == "anthropic":
        translated_body = translate_anthropic(content, system_prompt, glossary_prompt, style_rules, config)
        fm_new, translated_body = split_frontmatter(translated_body)
        if fm_new:
            fm = fm_new
    else:
        print(f"Error: Unknown engine '{engine}'", file=sys.stderr)
        sys.exit(1)

    # Update frontmatter for output
    if fm:
        fm["lang"] = "en"

    # Assemble output
    if fm:
        output_content = render_frontmatter(fm) + "\n\n" + translated_body
    else:
        output_content = translated_body

    # Compute output path
    if output_path is None:
        output_path = compute_output_path(input_path, config)

    # Result metadata
    result = {
        "input": str(input_path),
        "output": str(output_path),
        "engine": engine,
        "risk_level": risk,
        "terms_used": len(relevant_terms),
        "source_chars": len(content),
        "translated_chars": len(output_content),
        "dry_run": dry_run,
    }

    if dry_run:
        print("=== DRY RUN — Translation Preview ===")
        print(f"Input:  {input_path}")
        print(f"Output: {output_path}")
        print(f"Engine: {engine}")
        print(f"Risk:   {risk}")
        print(f"Terms:  {len(relevant_terms)} relevant terms loaded")
        print(f"Chars:  {len(content)} zh → {len(output_content)} en")
        print("=" * 40)
        print(output_content[:2000])
        if len(output_content) > 2000:
            print(f"\n... ({len(output_content) - 2000} more characters)")
    else:
        # Write output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(output_content, encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    return result


def main():
    parser = argparse.ArgumentParser(description="CRM Documentation Translation Pipeline")
    parser.add_argument("input", help="Path to Chinese Markdown source file")
    parser.add_argument("--output", "-o", help="Output path (default: mirrors zh→en directory)")
    parser.add_argument("--engine", "-e", choices=["mock", "openai", "anthropic", "deepl"],
                        help="Translation engine (default: from config.yaml)")
    parser.add_argument("--dry-run", "-d", action="store_true",
                        help="Preview translation without writing to disk")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: File not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output) if args.output else None
    translate_document(input_path, output_path, args.engine, args.dry_run)


if __name__ == "__main__":
    main()
