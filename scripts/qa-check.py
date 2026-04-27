#!/usr/bin/env python3
"""
qa-check.py — CRM 文档自动化质量检查脚本

检查中文源内容和英文翻译的质量，输出 LISA QA 加权评分。

用法:
    python scripts/qa-check.py <file1.md> [file2.md ...] [--report <report.json>] [--lang <zh|en|auto>]

示例:
    python scripts/qa-check.py docs/zh/service/field-service/create-work-order.md
    python scripts/qa-check.py docs/en/service/field-service/create-work-order.md --report qa-report.json
"""

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Error: pyyaml is required. Run: pip install pyyaml", file=sys.stderr)
    sys.exit(1)


SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent
RULES_PATH = SCRIPT_DIR / "qa-rules.yaml"


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def load_rules() -> dict:
    with open(RULES_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_glossary() -> list[dict]:
    config_path = SCRIPT_DIR / "config.yaml"
    with open(config_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    glossary_path = PROJECT_ROOT / config["terminology"]["glossary_path"]
    with open(glossary_path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Frontmatter parsing
# ---------------------------------------------------------------------------

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def parse_frontmatter(content: str) -> tuple[dict | None, str]:
    match = FRONTMATTER_RE.match(content)
    if not match:
        return None, content
    try:
        fm = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return None, content
    return fm, content[match.end():]


def detect_language(filepath: str, fm: dict | None) -> str:
    """Detect document language from frontmatter or path."""
    if fm and "lang" in fm:
        return fm["lang"]
    if "/zh/" in filepath:
        return "zh"
    if "/en/" in filepath:
        return "en"
    return "zh"  # default


# ---------------------------------------------------------------------------
# Chinese checks
# ---------------------------------------------------------------------------

def count_chinese_chars(text: str) -> int:
    """Count Chinese characters in text."""
    return len(re.findall(r"[\u4e00-\u9fff]", text))


def check_sentence_length(body: str, rules: dict) -> list[dict]:
    """Check Chinese sentence length limits."""
    errors = []
    config = rules["chinese_checks"]["sentence_length"]
    if not config["enabled"]:
        return errors

    max_no_comma = config["max_no_comma"]
    max_with_comma = config["max_with_comma"]
    severity = config["severity"]

    # Split by Chinese period, question mark, exclamation mark
    sentences = re.split(r"[。！？\n]", body)
    for i, sentence in enumerate(sentences):
        sentence = sentence.strip()
        if not sentence:
            continue
        # Skip non-Chinese content (code blocks, tables, etc.)
        if count_chinese_chars(sentence) < 3:
            continue
        # Skip lines that are markdown formatting
        if sentence.startswith(("#", "|", "-", ">", "```", "!")):
            continue

        char_count = len(sentence)
        has_comma = "，" in sentence

        if not has_comma and char_count > max_no_comma:
            errors.append({
                "check": "sentence_length",
                "severity": severity,
                "message": f"Sentence without comma exceeds {max_no_comma} chars ({char_count} chars)",
                "context": sentence[:60] + "..." if len(sentence) > 60 else sentence,
            })
        elif has_comma and char_count > max_with_comma:
            errors.append({
                "check": "sentence_length",
                "severity": severity,
                "message": f"Sentence with comma exceeds {max_with_comma} chars ({char_count} chars)",
                "context": sentence[:60] + "..." if len(sentence) > 60 else sentence,
            })

    return errors


def check_pangu_spacing(body: str, rules: dict) -> list[dict]:
    """Check for missing spaces between Chinese and English/numbers."""
    errors = []
    config = rules["chinese_checks"]["pangu_spacing"]
    if not config["enabled"]:
        return errors

    severity = config["severity"]

    # Pattern: Chinese char directly adjacent to ASCII letter/digit (no space)
    # But skip inside markdown links, image refs, code blocks
    lines = body.split("\n")
    for line_num, line in enumerate(lines, 1):
        # Skip code blocks, links, images
        if line.strip().startswith(("```", "![", "[", "|", ">")):
            continue

        # Chinese followed by ASCII letter/digit without space
        matches = re.finditer(r"([\u4e00-\u9fff])([A-Za-z0-9])", line)
        for m in matches:
            errors.append({
                "check": "pangu_spacing",
                "severity": severity,
                "message": f"Missing space between Chinese and English/number at line {line_num}",
                "context": line[max(0, m.start() - 10):m.end() + 10],
            })

        # ASCII letter/digit followed by Chinese without space
        matches = re.finditer(r"([A-Za-z0-9])([\u4e00-\u9fff])", line)
        for m in matches:
            # Skip common patterns like "API接口" in glossary terms
            errors.append({
                "check": "pangu_spacing",
                "severity": severity,
                "message": f"Missing space between English/number and Chinese at line {line_num}",
                "context": line[max(0, m.start() - 10):m.end() + 10],
            })

    return errors


def check_zh_terminology(body: str, glossary: list[dict], rules: dict) -> list[dict]:
    """Check Chinese terminology consistency against glossary."""
    errors = []
    config = rules["chinese_checks"]["terminology_consistency"]
    if not config["enabled"]:
        return errors

    severity = config["severity"]

    for term in glossary:
        for prohibited in term.get("prohibited", []):
            # Extract the actual prohibited term (before the parenthetical note)
            prohibited_term = prohibited.split("(")[0].split("（")[0].strip()
            if prohibited_term and prohibited_term in body:
                errors.append({
                    "check": "terminology_consistency",
                    "severity": severity,
                    "message": f"Prohibited term '{prohibited_term}' found. Use '{term['zh_term']}' instead.",
                    "context": prohibited_term,
                })

    return errors


# ---------------------------------------------------------------------------
# English checks
# ---------------------------------------------------------------------------

def check_untranslated_chinese(body: str, rules: dict) -> list[dict]:
    """Detect untranslated Chinese characters in English document."""
    errors = []
    config = rules["english_checks"]["untranslated_chinese"]
    if not config["enabled"]:
        return errors

    severity = config["severity"]
    exceptions = config.get("exceptions", [])

    # Find Chinese character sequences outside of code blocks
    in_code_block = False
    lines = body.split("\n")
    for line_num, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue

        # Find Chinese character runs
        chinese_runs = re.findall(r"[\u4e00-\u9fff]+", line)
        for run in chinese_runs:
            # Check if it's an exception
            is_exception = any(exc in run for exc in exceptions)
            if not is_exception:
                errors.append({
                    "check": "untranslated_chinese",
                    "severity": severity,
                    "message": f"Untranslated Chinese text found at line {line_num}: '{run}'",
                    "context": run,
                })

    return errors


def check_en_terminology(body: str, glossary: list[dict], rules: dict) -> list[dict]:
    """Check English terminology consistency against glossary."""
    errors = []
    config = rules["english_checks"]["terminology_consistency"]
    if not config["enabled"]:
        return errors

    severity = config["severity"]

    # Check if any Chinese terms from glossary appear in English doc (should be translated)
    for term in glossary:
        if term["zh_term"] in body:
            # This Chinese term was not translated
            errors.append({
                "check": "en_terminology_consistency",
                "severity": severity,
                "message": f"Chinese term '{term['zh_term']}' not translated to '{term['en_term']}'",
                "context": term["zh_term"],
            })

    return errors


def check_markdown_structure(body: str, rules: dict) -> list[dict]:
    """Check Markdown structure integrity."""
    errors = []
    config = rules["english_checks"]["markdown_structure"]
    if not config["enabled"]:
        return errors

    severity = config["severity"]

    # Check heading hierarchy (no skipping levels)
    headings = re.findall(r"^(#{1,6})\s", body, re.MULTILINE)
    prev_level = 0
    for h in headings:
        level = len(h)
        if prev_level > 0 and level > prev_level + 1:
            errors.append({
                "check": "markdown_structure",
                "severity": severity,
                "message": f"Heading level skipped: H{prev_level} → H{level}",
                "context": h,
            })
        prev_level = level

    # Check for broken table formatting
    table_lines = [l for l in body.split("\n") if l.strip().startswith("|")]
    for line in table_lines:
        pipe_count = line.count("|")
        if pipe_count < 2:
            errors.append({
                "check": "markdown_structure",
                "severity": severity,
                "message": "Malformed table row (fewer than 2 pipe characters)",
                "context": line[:60],
            })

    return errors


def check_number_date_format(body: str, rules: dict) -> list[dict]:
    """Check for Chinese date/number formats that should be converted."""
    errors = []
    config = rules["english_checks"]["number_date_format"]
    if not config["enabled"]:
        return errors

    severity = config["severity"]

    # Chinese date format: YYYY年MM月DD日
    chinese_dates = re.findall(r"\d{4}年\d{1,2}月\d{1,2}日", body)
    for date in chinese_dates:
        errors.append({
            "check": "number_date_format",
            "severity": severity,
            "message": f"Chinese date format not converted: '{date}'",
            "context": date,
        })

    return errors


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def count_words(body: str, lang: str) -> int:
    """Count words in document body."""
    if lang == "zh":
        # For Chinese, count characters (excluding punctuation and whitespace)
        return len(re.findall(r"[\u4e00-\u9fff]", body)) + len(re.findall(r"[A-Za-z]+", body))
    else:
        # For English, count whitespace-separated tokens
        return len(body.split())


def compute_score(errors: list[dict], word_count: int, rules: dict) -> dict:
    """Compute LISA QA weighted score."""
    weights = rules["severity_weights"]
    thresholds = rules["thresholds"]

    weighted_total = 0
    by_severity = {"critical": 0, "major": 0, "minor": 0}

    for error in errors:
        sev = error["severity"]
        weight = weights.get(sev, 1)
        weighted_total += weight
        by_severity[sev] = by_severity.get(sev, 0) + 1

    error_rate = weighted_total / max(word_count, 1)

    if error_rate <= thresholds["pass"]:
        status = "PASS"
    elif error_rate <= thresholds["needs_fix"]:
        status = "NEEDS_FIX"
    else:
        status = "FAIL"

    return {
        "word_count": word_count,
        "total_errors": len(errors),
        "by_severity": by_severity,
        "weighted_score": weighted_total,
        "error_rate": round(error_rate, 6),
        "error_rate_pct": f"{error_rate * 100:.2f}%",
        "status": status,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def check_file(filepath: str, lang_override: str | None = None) -> dict:
    """Run all QA checks on a single file."""
    path = Path(filepath)
    if not path.exists():
        return {"file": filepath, "valid": False, "errors": [{"check": "file", "severity": "critical",
                "message": f"File not found: {filepath}", "context": ""}], "score": {}}

    content = path.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(content)
    lang = lang_override or detect_language(filepath, fm)

    rules = load_rules()
    glossary = load_glossary()
    errors = []

    if lang == "zh":
        errors.extend(check_sentence_length(body, rules))
        errors.extend(check_pangu_spacing(body, rules))
        errors.extend(check_zh_terminology(body, glossary, rules))
    elif lang == "en":
        errors.extend(check_untranslated_chinese(body, rules))
        errors.extend(check_en_terminology(body, glossary, rules))
        errors.extend(check_markdown_structure(body, rules))
        errors.extend(check_number_date_format(body, rules))

    word_count = count_words(body, lang)
    score = compute_score(errors, word_count, rules)

    return {
        "file": filepath,
        "lang": lang,
        "valid": score["status"] == "PASS",
        "errors": errors,
        "score": score,
    }


def main():
    parser = argparse.ArgumentParser(description="CRM Documentation QA Checker")
    parser.add_argument("files", nargs="+", help="Markdown files to check")
    parser.add_argument("--report", "-r", help="Output JSON report path")
    parser.add_argument("--lang", "-l", choices=["zh", "en", "auto"], default="auto",
                        help="Document language (default: auto-detect)")
    args = parser.parse_args()

    lang_override = None if args.lang == "auto" else args.lang
    results = []
    all_pass = True

    for filepath in args.files:
        result = check_file(filepath, lang_override)
        results.append(result)
        # Print summary line
        status = result["score"].get("status", "ERROR")
        error_count = result["score"].get("total_errors", 0)
        error_rate = result["score"].get("error_rate_pct", "N/A")
        print(f"{'✅' if status == 'PASS' else '❌'} {filepath} — {status} ({error_count} errors, rate: {error_rate})")
        if status != "PASS":
            all_pass = False
            # Print top errors
            for err in result["errors"][:5]:
                print(f"   [{err['severity'].upper()}] {err['message']}")
            if len(result["errors"]) > 5:
                print(f"   ... and {len(result['errors']) - 5} more errors")

    if args.report:
        report_path = Path(args.report)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"\nReport written to: {args.report}")

    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
