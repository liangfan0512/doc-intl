#!/usr/bin/env python3
"""
validate-structure.py — Markdown 文档结构验证脚本

验证 Markdown 文件的 YAML frontmatter 完整性和章节结构合规性。
作为 R5 QA 体系的基础组件，供 qa-check.py 调用或独立使用。

用法:
    python scripts/validate-structure.py <file1.md> [file2.md ...]

输出:
    每个文件输出一行 JSON: {"file": "path", "valid": true/false, "errors": [...]}

退出码:
    0 — 所有文件验证通过
    1 — 存在验证错误
"""

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print(
        json.dumps(
            {
                "file": "",
                "valid": False,
                "errors": ["pyyaml is not installed. Run: pip install pyyaml"],
            }
        )
    )
    sys.exit(1)


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REQUIRED_FRONTMATTER_FIELDS = [
    "type",
    "module",
    "title",
    "last_updated",
    "target_role",
    "lang",
]

VALID_TYPES = {"concept", "task", "reference", "tutorial"}

# Required sections per document type (order matters)
REQUIRED_SECTIONS: dict[str, list[str]] = {
    "concept": ["概述", "核心概念", "工作原理"],
    "task": ["前置条件", "操作步骤", "预期结果", "故障排除"],
    "reference": ["概述", "字段说明"],
    "tutorial": ["学习目标", "场景描述", "引导式步骤", "小结"],
}

MAX_TASK_STEPS = 12


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------


def parse_frontmatter(content: str) -> tuple[dict | None, str, list[str]]:
    """Extract YAML frontmatter and body from Markdown content.

    Returns (frontmatter_dict | None, body, errors).
    """
    errors: list[str] = []
    pattern = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
    match = pattern.match(content)
    if not match:
        return None, content, ["Missing YAML frontmatter block (---...---)"]

    raw_yaml = match.group(1)
    body = content[match.end() :]

    try:
        fm = yaml.safe_load(raw_yaml)
    except yaml.YAMLError as exc:
        return None, body, [f"Invalid YAML in frontmatter: {exc}"]

    if not isinstance(fm, dict):
        return None, body, ["Frontmatter is not a YAML mapping"]

    return fm, body, errors


def validate_frontmatter(fm: dict) -> list[str]:
    """Check that all required frontmatter fields are present."""
    errors: list[str] = []
    for field in REQUIRED_FRONTMATTER_FIELDS:
        if field not in fm:
            errors.append(f"Missing required frontmatter field: '{field}'")

    doc_type = fm.get("type")
    if doc_type is not None and doc_type not in VALID_TYPES:
        errors.append(
            f"Invalid document type '{doc_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_TYPES))}"
        )

    return errors


def extract_h2_sections(body: str) -> list[str]:
    """Return an ordered list of H2 heading texts found in the body."""
    return re.findall(r"^##\s+(.+)$", body, re.MULTILINE)


def validate_sections(doc_type: str, h2_sections: list[str]) -> list[str]:
    """Validate required sections exist and appear in the correct order."""
    errors: list[str] = []
    required = REQUIRED_SECTIONS.get(doc_type, [])
    if not required:
        return errors

    # Check existence
    for section in required:
        if section not in h2_sections:
            errors.append(
                f"Missing required section '## {section}' for type '{doc_type}'"
            )

    # Check order among present required sections
    present_required = [s for s in required if s in h2_sections]
    if len(present_required) >= 2:
        indices = [h2_sections.index(s) for s in present_required]
        for i in range(len(indices) - 1):
            if indices[i] >= indices[i + 1]:
                errors.append(
                    f"Section order error: '## {present_required[i]}' "
                    f"must appear before '## {present_required[i + 1]}'"
                )

    return errors


def count_numbered_list_items(body: str, section_name: str) -> int | None:
    """Count numbered list items in a specific H2 section.

    Returns the count, or None if the section is not found.
    """
    # Find the section content between this H2 and the next H2 (or end)
    pattern = re.compile(
        rf"^##\s+{re.escape(section_name)}\s*\n(.*?)(?=^##\s|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(body)
    if not match:
        return None

    section_content = match.group(1)
    items = re.findall(r"^\d+\.\s+", section_content, re.MULTILINE)
    return len(items)


def validate_task_steps(body: str) -> list[str]:
    """For task documents, validate the numbered list in 操作步骤."""
    errors: list[str] = []
    count = count_numbered_list_items(body, "操作步骤")
    if count is None:
        # Section missing — already reported by validate_sections
        return errors
    if count == 0:
        errors.append("Section '## 操作步骤' must contain a numbered list")
    elif count > MAX_TASK_STEPS:
        errors.append(
            f"Section '## 操作步骤' has {count} steps (maximum is {MAX_TASK_STEPS})"
        )
    return errors


# ---------------------------------------------------------------------------
# Main validation
# ---------------------------------------------------------------------------


def validate_file(filepath: str) -> dict:
    """Validate a single Markdown file. Returns a result dict."""
    result: dict = {"file": filepath, "valid": True, "errors": []}

    path = Path(filepath)
    if not path.exists():
        result["valid"] = False
        result["errors"].append(f"File not found: {filepath}")
        return result

    if not path.suffix.lower() == ".md":
        result["valid"] = False
        result["errors"].append(f"Not a Markdown file: {filepath}")
        return result

    content = path.read_text(encoding="utf-8")

    # 1. Parse frontmatter
    fm, body, parse_errors = parse_frontmatter(content)
    result["errors"].extend(parse_errors)

    if fm is None:
        result["valid"] = False
        return result

    # 2. Validate frontmatter fields
    fm_errors = validate_frontmatter(fm)
    result["errors"].extend(fm_errors)

    doc_type = fm.get("type")
    if doc_type not in VALID_TYPES:
        result["valid"] = len(result["errors"]) == 0
        return result

    # 3. Extract H2 sections and validate structure
    h2_sections = extract_h2_sections(body)
    section_errors = validate_sections(doc_type, h2_sections)
    result["errors"].extend(section_errors)

    # 4. Task-specific: validate step count
    if doc_type == "task":
        step_errors = validate_task_steps(body)
        result["errors"].extend(step_errors)

    result["valid"] = len(result["errors"]) == 0
    return result


def main() -> None:
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <file1.md> [file2.md ...]", file=sys.stderr)
        sys.exit(1)

    all_valid = True
    results = []

    for filepath in sys.argv[1:]:
        result = validate_file(filepath)
        results.append(result)
        print(json.dumps(result, ensure_ascii=False))
        if not result["valid"]:
            all_valid = False

    sys.exit(0 if all_valid else 1)


if __name__ == "__main__":
    main()
