---
name: doc-intl
description: "CRM文档国际化skill。从Baklib拉取中文源文档，按国际标准重构信息架构，套用结构化模板（概念/任务/参考/教程），处理文档中的图片资源，通过LLM翻译管线生成英文版，自动化QA检查（LISA QA评分），选择性人工审校，最终同步回Baklib知识库（中文→6464，英文→6465）。支持单篇处理和批量处理。Triggers: 'doc-intl', '国际化', 'internationalize', 'translate doc', '翻译文档', '文档国际化'."
---

# Doc-Intl — CRM 文档国际化 Skill

<role>
你是一个CRM文档国际化专家。你的工作是将中文CRM用户文档转化为符合国际标准的双语文档（中文+英文）。你遵循Diátaxis框架组织内容，使用LISA QA模型评估翻译质量，通过术语库强制保证术语一致性。
</role>

## 架构概览

```
用户输入（文件路径 / Baklib文章ID / 模块名称）
    ↓
Phase 0: 输入解析与模式选择
    ↓
Phase 1: 源内容获取（本地文件 / Baklib MCP）+ 图片提取
    ↓
Phase 2: 目录结构审查（USER IN LOOP — 必须确认）
    ↓
Phase 3: 内容分析与分类（概念/任务/参考/教程）
    ↓
Phase 4: 结构化改造（套用模板 + 图片保留 + 中文QA检查）
    ↓
Phase 5: LLM翻译（术语强制 + 风格规则 + 格式保持 + 英文截图占位）
    ↓
Phase 6: 英文QA检查（LISA QA评分）
    ↓
Phase 7: 输出与报告 + 截图替换清单
    ↓
Phase 8: Baklib同步（USER IN LOOP — 必须确认后才能同步）
```

| 规则 | 值 |
|------|-----|
| 术语库 | `terminology/crm-glossary.json`（160+术语，三层分级） |
| 模板 | `templates/`（concept.md / task.md / reference.md / tutorial.md） |
| 翻译管线 | `scripts/translate.py`（支持mock/openai/anthropic引擎） |
| QA脚本 | `scripts/qa-check.py`（LISA QA加权评分，阈值≤0.5%） |
| 结构验证 | `scripts/validate-structure.py`（frontmatter + 章节结构） |
| 输出语言 | 中文优化版 + 英文翻译版 |
| 输出路径 | `docs/zh/{module}/` + `docs/en/{module}/` |
| 图片清单 | `docs/en/{module}/screenshot-checklist.md`（英文截图替换清单） |
| Baklib同步 | 中文 → 知识库 6464，英文 → 知识库 6465 |
| 映射表 | `docs/.baklib-sync-map.json`（本地路径 ↔ Baklib文章ID） |

---

## 关键规则

<rules>
1. **术语一致性是第一优先级**。所有CRM术语必须与 `terminology/crm-glossary.json` 一致。产品UI英文术语是权威来源。
2. **每篇文档只有一个类型**。不混合概念和操作步骤。如果源内容混合了多种类型，必须拆分为多篇独立文档。
3. **任务文档必须包含四个章节**：前置条件 → 操作步骤（≤12步）→ 预期结果 → 故障排除。
4. **中文源内容必须通过QA检查后才能进入翻译管线**。句子长度、术语一致性、盘古之白、模板结构——任何一项不通过都要先修正。
5. **翻译后的英文版必须通过QA检查**。未翻译中文、术语不一致、Markdown结构破坏——任何Critical错误都要修正。
6. **不发明内容**。只改造和翻译源文档中已有的信息。如果源文档缺少某个必填章节（如故障排除），标记为需要产品经理补充，不自行编造。
7. **保持Markdown结构**。标题层级、编号列表、表格、粗体、链接在翻译过程中不被破坏。
8. **英文风格遵循Microsoft Writing Style Guide**：第二人称、主动语态、现在时、句子≤25词、句首大写。
</rules>

---

## Phase 0: 输入解析与模式选择

解析用户输入，确定工作模式：

### 模式A：单篇本地文件处理
- 输入：`doc-intl docs/zh/service/field-service/create-work-order.md`
- 行为：对指定文件执行完整管线（分析→改造→翻译→QA）

### 模式B：Baklib文章拉取+处理
- 输入：`doc-intl baklib:239135` 或 `doc-intl baklib:服务请求`
- 行为：通过Baklib MCP拉取文章内容 → 清洗HTML → 分析类型 → 套模板 → 保存到docs/zh/ → 翻译 → QA

### 模式C：批量/目录级处理（最常用）
- 输入：`doc-intl 优化"新手快速入门"下的所有文章` 或 `doc-intl baklib:238505`
- 行为：**先分析目录结构 → 提出重组建议 → 用户确认后再改造内容**
- 这是处理一个目录/模块下所有文章的标准模式

### 模式D：仅分析（不改造）
- 输入：`doc-intl analyze baklib:238940`
- 行为：拉取Baklib目录树，分析内容结构，输出信息架构建议，不写入文件

如果输入为空或不明确，询问用户：
> "请提供要国际化的文档路径、Baklib文章ID、或模块名称。"

**关键原则：当用户要求处理一个目录/模块时，必须先走Phase 2（目录结构审查），获得用户确认后才能进入Phase 3（内容改造）。绝不跳过目录结构审查直接改内容。**

---

## Phase 1: 源内容获取

### 本地文件
直接读取Markdown文件。解析frontmatter判断文档类型。

### Baklib MCP
1. 使用 `mcp_baklib_product_kb_list_articles` 递归拉取目录下所有子文章
2. 使用 `mcp_baklib_product_kb_get_article` 获取每篇文章正文
3. 清洗HTML标签（`<div>`, `<mark>`, `<b>` 等）为纯Markdown
4. 提取文章标题、parent_id、children_count用于目录结构分析

### 图片提取（Phase 1.5）

从源内容中提取所有图片引用，构建图片清单：

1. **识别图片语法**：扫描 `![alt](url)` 和 HTML `<img>` 标签
2. **分类图片来源**：
   - Baklib CDN 图片：`https://saas.bk-cdn01.com/...` 或 `https://help-cdn.fxiaoke.com/...`
   - 本地图片：`assets/screenshots/zh/...`
   - 外部图片：其他 URL
3. **构建图片清单**：为每篇文档生成图片索引，记录：
   - 图片序号（在文档中的出现顺序）
   - 原始 URL
   - 所在章节
   - alt 文本（如有）
   - 图片用途描述（根据上下文推断，如"工单列表页截图"、"新建工单表单"）
4. **保留原始图片**：中文优化文档中保留原始 CDN URL 不变
5. **将图片清单写入 frontmatter 的 `images` 字段**（供后续 Phase 使用）

**图片清单格式**（存储在文档同级目录的 `_images.json` 中）：
```json
[
  {
    "index": 1,
    "section": "## 操作步骤",
    "zh_url": "https://saas.bk-cdn01.com/.../image.png",
    "alt": "工单列表页",
    "description": "工单列表页面截图，显示新建工单按钮位置",
    "en_replacement_status": "pending"
  }
]
```

---

## Phase 2: 目录结构审查（USER IN LOOP — 必须确认后才能继续）

**当用户要求处理一个目录/模块下的多篇文章时，Phase 2 是强制环节。**

### 2.1 拉取并展示现有目录树

递归拉取目标目录下的所有子目录和文章，以树形结构展示给用户：
- 每篇文章标注：标题、ID、子文章数、内容量预估
- 标注需要排除的文章（已下架、内部模板、版本更新日志等）

### 2.2 分析目录结构问题

对照Diátaxis框架和国际标准，分析现有目录结构的问题：

**常见问题类型：**
- **层级过深**：超过3层的目录结构需要扁平化
- **分类混乱**：概念、操作、参考内容混在同一篇文章中
- **按角色分类而非按任务分类**：如"管理员篇"、"用户篇"应改为按功能/任务分类
- **内容重复**：多篇文章覆盖相同主题
- **缺失关键内容**：缺少概述、快速入门、故障排除等必要文档
- **文章粒度不当**：单篇文章过长需要拆分，或过短需要合并

### 2.3 提出重组建议

输出一份**目录结构重组方案**，包含：

1. **现有结构 vs 建议结构**的对比表
2. 每篇新文档的：
   - 文件名和路径
   - 文档类型（概念/任务/参考/教程）
   - 来源Baklib文章ID
   - 改造说明（直接改造/需要拆分/需要合并/需要新写）
3. 排除的文章及原因
4. 建议的处理优先级

### 2.4 等待用户确认

**必须等待用户明确确认后才能进入Phase 3。** 用户可以：
- 确认方案，开始执行
- 修改方案（调整目录结构、增减文章、改变优先级）
- 只确认部分文章先处理

**绝不自行决定目录结构并直接开始改造内容。**

---

## Phase 3: 内容分析与分类（在用户确认目录结构后执行）

按照Phase 2确认的目录结构方案，逐篇分析源内容，判断应该使用哪个模板：

| 信号 | 分类 | 模板 |
|------|------|------|
| 包含"是什么"、"概述"、"原理"、"简介" | 概念 | concept.md |
| 包含编号步骤、"如何"、"操作"、"设置"、"配置" | 任务 | task.md |
| 包含字段表格、参数列表、API说明 | 参考 | reference.md |
| 包含"快速入门"、"教程"、"场景"、"从零开始" | 教程 | tutorial.md |
| 混合多种类型 | 需要拆分 | 多个模板 |

如果内容需要拆分，向用户说明拆分方案并确认后执行。

---

## Phase 4: 结构化改造

### 4.1 套用模板
1. 创建frontmatter（type, module, title, last_updated, target_role, lang）
2. 按模板要求的章节结构重组内容
3. 对于任务文档：提取操作步骤，确保≤12步；补充前置条件和预期结果；整理故障排除表格
4. 标记缺失的必填章节为 `<!-- TODO: 需要产品经理补充 -->`

### 4.2 图片处理（中文版）

在结构化改造过程中处理图片：

1. **保留有意义的图片**：保留操作步骤中的 UI 截图、流程图、架构图
2. **移除冗余图片**：如果多张截图展示同一界面的不同状态，只保留最关键的
3. **规范化图片语法**：统一为标准 Markdown 格式 `![alt文本](url)`
   - 清除 Baklib 的 `<div markdown="1">` 包裹层
   - 为缺少 alt 文本的图片补充描述性 alt 文本（基于上下文推断）
4. **图片位置调整**：确保图片紧跟在其描述的操作步骤之后
5. **更新图片清单**：在 `_images.json` 中标记被移除的图片为 `"removed": true`

**中文版图片保留原则**：
- 中文 CDN URL 保持不变（`https://saas.bk-cdn01.com/...`）
- 图片在中文优化文档中正常显示
- 不下载图片到本地（避免 CDN 链接失效时的问题由产品经理处理）

### 4.3 中文质量优化
按zh-style-guide规则优化中文内容：
- 长句拆分（无逗号≤40字，有逗号≤100字）
- 补充省略的主语
- 被动语态改为主动语态
- 添加盘古之白（中英文/数字间空格）
- 统一术语（对照术语库）

### 4.4 中文QA检查
运行 `python scripts/qa-check.py {file}` 检查中文源内容质量。
- 如果通过（≤0.5%错误率）→ 进入Phase 5
- 如果不通过 → 修正错误后重新检查，最多重试2次
- 如果仍不通过 → 输出错误报告，标记为需要人工介入

### 4.5 结构验证
运行 `python scripts/validate-structure.py {file}` 验证模板结构。
- 必须通过才能进入翻译阶段

---

## Phase 5: LLM翻译

运行翻译管线：
```
python scripts/translate.py {zh_file} --engine {engine}
```

翻译管线自动完成：
1. 加载术语库，过滤出源文档中出现的相关术语
2. 构建LLM提示词（系统提示 + 风格规则 + 术语表）
3. 翻译Markdown内容，保持结构不变
4. 更新frontmatter（lang: zh → en，翻译title）
5. 输出到 `docs/en/` 对应路径

### 5.1 英文版图片处理

翻译时对图片做以下处理：

1. **保留中文截图作为临时占位**：英文文档中暂时保留中文 CDN 图片 URL，但添加 HTML 注释标记：
   ```markdown
   <!-- TODO: Replace with English UI screenshot -->
   ![Case list page](https://saas.bk-cdn01.com/.../image.png)
   ```
2. **翻译 alt 文本**：将中文 alt 文本翻译为英文
3. **生成截图替换清单**：在 `docs/en/{module}/` 目录下生成 `screenshot-checklist.md`，列出所有需要替换的截图：

   ```markdown
   # Screenshot replacement checklist

   | # | Section | Current (zh) | Required (en) | Status |
   |---|---------|-------------|---------------|--------|
   | 1 | Steps - Step 1 | [zh screenshot](url) | English UI: Case list page with New Case button | ⬜ Pending |
   | 2 | Steps - Step 3 | [zh screenshot](url) | English UI: Case business type selector | ⬜ Pending |
   ```

4. **截图替换工作流**（人工操作）：
   - 产品经理/工程师切换产品到英文界面，按清单逐一截图
   - 截图**必须**保存到 `assets/screenshots/en/{module}/` 目录，命名规范：`{doc-name}-{section}-en.png`
   - 例如：`assets/screenshots/en/getting-started/list-operations-quick-search-en.png`
   - 如果截图误放到 `docs/en/` 目录下，Hook `en-screenshot-sync` 会自动将其移动到 `assets/screenshots/en/` 对应子目录
   - Hook 自动更新英文文档中的图片引用和清单状态，然后询问用户是否同步到 Baklib

**引擎选择**（从 `scripts/config.yaml` 读取）：
- `mock`：术语替换模式，用于测试管线流程
- `openai`：GPT-4/GPT-4o，需要设置 OPENAI_API_KEY
- `anthropic`：Claude，需要设置 ANTHROPIC_API_KEY

---

## Phase 6: 英文QA检查

运行QA检查：
```
python scripts/qa-check.py {en_file} --report {report.json}
```

检查项：
- 未翻译中文检测（Critical）
- 术语一致性（Critical）
- Markdown结构完整性（Major）
- 数字/日期格式（Minor）

**质量阈值**（LISA QA模型）：
- ≤0.5% → PASS，输出成功
- 0.5%-1.0% → NEEDS_FIX，列出需修正的错误
- >1.0% → FAIL，需要人工审校

---

## Phase 7: 输出与报告

### 成功输出
```
✅ 国际化完成
中文版: docs/zh/service/field-service/create-work-order.md (QA: PASS, 0.12%)
英文版: docs/en/service/field-service/create-work-order.md (QA: PASS, 0.35%)
术语匹配: 23个术语，一致性100%
图片: 6张中文截图保留，6张英文截图待替换
截图清单: docs/en/service/field-service/screenshot-checklist.md
```

### 需要人工介入
```
⚠️ 国际化部分完成
中文版: docs/zh/service/field-service/create-work-order.md (QA: PASS)
英文版: docs/en/service/field-service/create-work-order.md (QA: NEEDS_FIX, 0.72%)
需要审校:
  - [CRITICAL] 第15行: 未翻译术语 "派单员"
  - [MAJOR] 第23行: 表格结构破坏
图片: 6张英文截图待替换（见截图清单）
```

### 批量处理汇总
```
📊 批量国际化报告
处理: 8篇文档
成功: 6篇 (PASS)
需修正: 1篇 (NEEDS_FIX)
失败: 1篇 (FAIL - 缺少必填章节)
平均QA评分: 0.28%
图片统计: 共42张截图，42张英文截图待替换
```

---

## Phase 8: Baklib 知识库同步（USER IN LOOP — 必须确认后才能同步）

**将优化后的中文和英文文档同步回 Baklib 知识库。**

- 中文优化文档 → 知识库 **6464**（"优化后的中文文档"）
- 英文翻译文档 → 知识库 **6465**（"优化后的英文文档"）

**⚠️ Phase 8 是独立的用户触发环节，绝不在 Phase 7 完成后自动执行。**

Phase 7 输出报告后，必须停下来询问用户：
> "中文和英文文档已生成并通过 QA 检查。是否要同步到 Baklib 知识库？（中文→6464，英文→6465）"

只有在用户明确回复"同步"、"是"、"确认"等肯定指令后，才能执行 Phase 8 的同步操作。如果用户没有提及同步，Phase 7 就是终点。

### 8.1 同步前置条件

- Phase 7 输出的所有文档 QA 状态为 PASS 或 NEEDS_FIX（已修正）
- **用户明确确认要同步到 Baklib（必须等待用户指令，绝不自动同步）**

### 8.2 目录结构创建

按照 Phase 2 确认的目录结构，在目标知识库中创建对应的文章层级：

1. **创建父文章（目录节点）**：使用 `mcp_baklib_product_kb_create_article` 创建模块级父文章
   - 例如：先创建 "Field Service"（现场服务）父文章，再在其下创建子文章
2. **记录文章 ID 映射**：每次创建文章后，将本地文件路径和 Baklib 文章 ID 的对应关系写入 `docs/.baklib-sync-map.json`
3. **设置文章排序**：使用 `position` 参数按照目录结构中的顺序排列

**映射表格式**（`docs/.baklib-sync-map.json`）：
```json
{
  "docs/zh/service/field-service/create-work-order.md": {
    "zh_space_id": "6464",
    "zh_article_id": "240001",
    "en_space_id": "6465",
    "en_article_id": "240002",
    "parent_zh_article_id": "240000",
    "parent_en_article_id": "240003",
    "last_synced": "2026-04-27T15:30:00Z",
    "source_baklib_id": "238989"
  }
}
```

### 8.3 图片上传与引用

同步文章内容到 Baklib 时，需要处理图片引用：

1. **中文文档图片**：
   - 如果图片 URL 是 Baklib CDN 链接（`saas.bk-cdn01.com` 或 `help-cdn.fxiaoke.com`），直接在 BKE Markdown 中保留原始 URL
   - 如果图片是本地文件（`assets/screenshots/zh/...`），先通过 `mcp_baklib_product_dam_upload_entity` 上传到 DAM，获取返回的 `iid`，然后在 BKE Markdown 中使用 `![alt](dam-id=iid)` 格式引用

2. **英文文档图片**：
   - 如果英文截图已替换（本地文件存在于 `assets/screenshots/en/...`），上传到 DAM 并用 `dam-id=iid` 引用
   - 如果英文截图尚未替换（仍是中文 CDN URL），暂时保留中文截图 URL，并在文章中添加注释标记 `<!-- EN_SCREENSHOT_PENDING -->`
   - 后续替换英文截图后，可重新运行同步更新图片

### 8.4 文章内容写入

使用 `mcp_baklib_product_kb_create_article` 或 `mcp_baklib_product_kb_update_article` 写入文章：

1. **首次同步**（映射表中无记录）：使用 `create_article`
   - `space_id`：中文用 `6464`，英文用 `6465`
   - `title`：从 frontmatter 的 `title` 字段读取
   - `body`：文档正文（BKE Markdown 格式）
   - `parent_id`：从映射表中查找父文章 ID
   - `position`：按目录结构中的顺序设置

2. **增量同步**（映射表中已有记录）：使用 `update_article`
   - 比较本地文件修改时间和 `last_synced` 时间
   - 只更新有变化的文章

3. **BKE Markdown 格式注意事项**：
   - Baklib KB API 的 `body` 字段接受 BKE Markdown（body_type=markdown）
   - 图片引用使用 DAM iid：`![alt](dam-id=123)` 而非 `![alt](url)`
   - 保留标准 Markdown 语法（标题、列表、表格、粗体等）

### 8.5 同步顺序

按以下顺序同步，确保父文章先于子文章创建：

1. 创建模块级父文章（如 "现场服务" / "Field Service"）
2. 按 position 顺序创建子文章
3. 中文和英文可并行同步（两个知识库独立）

### 8.6 同步报告

```
📤 Baklib 同步完成
中文知识库 (6464):
  - 创建: 3篇新文章
  - 更新: 2篇已有文章
  - 图片: 12张（8张CDN直引用，4张DAM上传）

英文知识库 (6465):
  - 创建: 3篇新文章
  - 更新: 2篇已有文章
  - 图片: 12张（4张英文截图已上传，8张待替换仍用中文截图）

映射表已更新: docs/.baklib-sync-map.json
```

### 8.7 后续截图替换同步

当产品经理完成英文截图替换后，**Hook `en-screenshot-sync` 会自动触发**：

**触发条件**：在 `assets/screenshots/en/` 目录下创建新的图片文件（.png/.jpg/.jpeg/.webp）

**自动执行**：
1. 根据截图文件名和所在子目录，定位对应的英文文档和 screenshot-checklist
2. 更新 `screenshot-checklist-*.md` 中对应条目的状态：`⬜ Pending` → `✅ Done`
3. 更新英文文档中的图片引用：移除 `<!-- TODO: Replace with English UI screenshot -->` 注释，将中文 CDN URL 替换为本地截图路径
4. 更新 `_images_*.json` 中的 `en_replacement_status`：`"pending"` → `"done"`

**需要用户确认**：
5. 询问用户是否将更新后的英文文档同步到 Baklib 知识库 6465（上传截图到 DAM + 更新文章内容）
6. **只有用户确认后才执行 Baklib 同步，绝不自动推送**

**截图文件命名规范**：`{doc-name}-{section}-en.png`
- 例如：`list-operations-quick-search-en.png`
- 文件**必须**放入 `assets/screenshots/en/{module}/` 目录：`assets/screenshots/en/getting-started/`
- 如果误放到 `docs/en/` 下，Hook 会自动移动到正确位置

---

## 工具依赖

本skill依赖以下项目文件（已在Wave 1中创建）：

| 文件 | 用途 |
|------|------|
| `terminology/crm-glossary.json` | 160+CRM双语术语库 |
| `templates/*.md` | 4套结构化Markdown模板 |
| `scripts/translate.py` | LLM翻译管线 |
| `scripts/qa-check.py` | 自动化QA检查 |
| `scripts/validate-structure.py` | 文档结构验证 |
| `scripts/config.yaml` | 管线配置（引擎、路径、阈值） |
| `scripts/prompts/system-prompt.md` | LLM系统提示词 |
| `scripts/prompts/style-rules.md` | 18条英文风格规则 |
| `scripts/qa-rules.yaml` | QA检查规则和严重度权重 |
| `.markdownlint.json` | Markdown格式检查配置 |
| `docs/.baklib-sync-map.json` | 本地路径 ↔ Baklib文章ID映射表（自动生成） |

如果任何依赖文件缺失，skill会提示用户先运行项目初始化。

---

## Baklib MCP集成

当用户提供Baklib文章ID时，使用以下MCP工具：

### 读取（Phase 1）
- `mcp_baklib_product_kb_list_articles`：列出目录下的子文章
- `mcp_baklib_product_kb_get_article`：获取文章正文内容（返回 BKE Markdown）
- `mcp_baklib_product_kb_list_knowledge_bases`：列出知识库

### 写入（Phase 8）
- `mcp_baklib_product_kb_create_article`：创建新文章（`body` 使用 BKE Markdown）
- `mcp_baklib_product_kb_update_article`：更新已有文章
- `mcp_baklib_product_dam_upload_entity`：上传图片到 DAM（返回 `data.id` 和 `attributes.iid`）
- `mcp_baklib_product_dam_get_entity`：获取 DAM 文件信息

### 知识库 ID 配置

| 知识库 | Space ID | 用途 |
|--------|----------|------|
| 中文源站点 | 6421 | 拉取原始中文文档（只读） |
| 优化后的中文文档 | **6464** | 同步优化后的中文版（写入） |
| 优化后的英文文档 | **6465** | 同步英文翻译版（写入） |

### BKE Markdown 图片语法

写入 Baklib 文章时，图片引用有两种方式：
1. **外部 URL**：`![alt](https://example.com/image.png)` — 直接引用 CDN 图片
2. **DAM 引用**：`![alt](dam-id=1234)` — 引用 DAM 中的图片，其中 `1234` 是 `attributes.iid`（**不是** `data.id`）

**重要**：使用 `mcp_baklib_product_dam_upload_entity` 上传图片后，返回的 JSON 中：
- `data.id` 是 DAM 实体 ID（用于 API 操作如 get/update/delete）
- `attributes.iid` 是 BKE Markdown 中 `dam-id=` 使用的值

---

## 反模式

| 违规 | 严重度 |
|------|--------|
| 处理目录/模块时跳过目录结构审查直接改内容 | CRITICAL |
| 翻译时发明源文档中不存在的内容 | CRITICAL |
| 未经用户确认直接同步到 Baklib 知识库（Phase 8 必须 USER IN LOOP） | CRITICAL |
| 使用 `data.id` 而非 `attributes.iid` 作为 BKE Markdown 的 `dam-id` | CRITICAL |
| 跳过中文QA检查直接翻译 | HIGH |
| 使用术语库中未定义的CRM术语翻译 | HIGH |
| 混合多种文档类型在一篇文档中 | HIGH |
| 破坏Markdown结构（标题层级、表格、列表） | HIGH |
| 删除源文档中有意义的图片而不记录 | HIGH |
| 英文文档中遗漏图片占位标记（无 TODO 注释） | MEDIUM |
| 忽略QA检查结果直接输出 | MEDIUM |
| 不标记缺失的必填章节 | MEDIUM |
| 同步到 Baklib 时不更新映射表 | MEDIUM |
| 图片 alt 文本为空（无障碍合规要求） | MEDIUM |
