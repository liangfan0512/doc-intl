# doc-intl — CRM 文档国际化技能

将中文 CRM 用户文档转化为符合国际标准的双语文档（中文 + 英文）。基于 Diátaxis 框架重构信息架构，通过 LLM 翻译管线生成英文版，LISA QA 模型自动评估质量，支持 Baklib 知识库双向同步。

## 核心能力

- **信息架构重构**：按 Diátaxis 框架（概念/任务/参考/教程）重新组织文档
- **结构化模板**：4 套标准模板，确保每篇文档类型单一、结构一致
- **LLM 翻译管线**：支持 OpenAI / Anthropic / Mock 引擎，术语强制 + 风格规则
- **自动化 QA**：LISA QA 加权评分，未翻译中文检测、术语一致性、Markdown 结构校验
- **术语库驱动**：160+ CRM 双语术语，三层分级，产品 UI 术语为权威来源
- **截图管理**：中文截图保留，英文截图占位 + 替换清单 + Hook 自动同步
- **Baklib 集成**：通过 MCP 拉取源文档、同步优化后的中英文文档到知识库

## 目录结构

```
.
├── .kiro/
│   ├── skills/doc-intl/SKILL.md          # 技能定义（Kiro 入口）
│   └── hooks/en-screenshot-sync.kiro.hook # 英文截图自动同步 Hook
│
├── scripts/                               # 自动化管线
│   ├── translate.py                       # LLM 翻译脚本
│   ├── qa-check.py                        # QA 检查脚本（LISA QA 评分）
│   ├── validate-structure.py              # 文档结构校验
│   ├── config.yaml                        # 管线配置（引擎、路径、阈值）
│   ├── qa-rules.yaml                      # QA 规则和严重度权重
│   └── prompts/
│       ├── system-prompt.md               # LLM 系统提示词
│       └── style-rules.md                 # 18 条英文风格规则
│
├── templates/                             # Diátaxis 文档模板
│   ├── concept.md                         # 概念模板
│   ├── task.md                            # 任务模板（≤12 步）
│   ├── reference.md                       # 参考模板
│   ├── tutorial.md                        # 教程模板
│   └── README.md                          # 模板使用指南
│
├── terminology/                           # 术语库
│   ├── crm-glossary.json                  # 160+ CRM 双语术语
│   └── README.md                          # 术语维护指南
│
├── docs/                                  # 文档目录（骨架 + 运行时输出）
│   ├── .baklib-sync-map.json              # Baklib 同步映射表
│   ├── index.md                           # VitePress 根首页
│   ├── zh/                                # 中文文档（源语言）
│   └── en/                                # 英文文档（翻译版本）
│
├── assets/screenshots/                    # 截图资源
│   ├── zh/                                # 中文 UI 截图
│   └── en/                                # 英文 UI 截图（替换用）
│
├── .markdownlint.json                     # Markdown 格式检查配置
├── package.json                           # Node 依赖（VitePress + markdownlint）
├── requirements.txt                       # Python 依赖
└── MAINTENANCE.md                         # 维护流程和 SLA
```

## 快速开始

### 环境准备

```bash
# Node 依赖（VitePress + markdownlint）
npm install

# Python 依赖（翻译管线 + QA 脚本）
pip install -r requirements.txt
```

### 在 Kiro 中使用

本技能通过 [Kiro](https://kiro.dev) AI 开发环境运行。在 Kiro 聊天中输入以下触发词：

```
doc-intl docs/zh/service/field-service/create-work-order.md
```

支持的输入模式：

| 模式 | 示例 | 说明 |
|------|------|------|
| 单篇本地文件 | `doc-intl docs/zh/xxx.md` | 对指定文件执行完整管线 |
| Baklib 文章 | `doc-intl baklib:239135` | 从 Baklib 拉取 → 改造 → 翻译 → QA |
| 批量/目录级 | `doc-intl 优化"现场服务"下的所有文章` | 先审查目录结构，确认后批量处理 |
| 仅分析 | `doc-intl analyze baklib:238940` | 只输出信息架构建议，不写入文件 |

### 手动运行脚本

```bash
# 翻译单篇文档（mock 引擎用于测试）
python scripts/translate.py docs/zh/getting-started/crm-overview.md

# QA 检查
python scripts/qa-check.py docs/en/getting-started/crm-overview.md

# 结构校验
python scripts/validate-structure.py docs/zh/getting-started/crm-overview.md

# Markdown 格式检查
npm run lint:md
```

## 处理流程

```
输入（文件路径 / Baklib 文章 ID / 模块名称）
  ↓
Phase 1: 源内容获取 + 图片提取
  ↓
Phase 2: 目录结构审查（需用户确认）
  ↓
Phase 3: 内容分析与分类
  ↓
Phase 4: 结构化改造 + 中文 QA
  ↓
Phase 5: LLM 翻译 + 英文截图占位
  ↓
Phase 6: 英文 QA 检查
  ↓
Phase 7: 输出报告 + 截图替换清单
  ↓
Phase 8: Baklib 同步（需用户确认）
```

## Baklib 集成

需要配置 Baklib MCP Server（`.kiro/settings/mcp.json`）。知识库 ID：

| 知识库 | Space ID | 用途 |
|--------|----------|------|
| 中文源站点 | 6421 | 拉取原始中文文档（只读） |
| 优化后的中文文档 | 6464 | 同步中文版（写入） |
| 优化后的英文文档 | 6465 | 同步英文版（写入） |

## 质量标准

- **QA 阈值**：错误率 ≤ 0.5% 为 PASS，0.5%-1.0% 为 NEEDS_FIX，>1.0% 为 FAIL
- **术语一致性**：所有 CRM 术语必须与 `terminology/crm-glossary.json` 一致
- **英文风格**：遵循 Microsoft Writing Style Guide（第二人称、主动语态、≤25 词/句）
- **文档结构**：每篇文档只有一个类型，任务文档必须包含前置条件/步骤/结果/故障排除

## 许可证

私有项目，仅限内部使用。
