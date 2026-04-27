# 文档站点部署与维护协议

> 本文档定义 ShareCRM 双语用户手册的维护流程、触发条件、SLA 和职责分工。

---

## 1. 触发条件

以下情况发生时，需要启动文档更新流程：

| 触发类型 | 说明 | 示例 |
|---------|------|------|
| UI 变更 | 产品界面发生可见变化（按钮、菜单、页面布局） | 工单列表页新增筛选条件 |
| 新功能上线 | 产品发布新功能或新模块 | 新增"服务计划"模块 |
| 术语变更 | 产品术语或品牌名称发生变化 | "服务通"更名为"现场服务" |
| 缺陷修复 | 修复了影响用户操作流程的缺陷 | 修复工单创建页面字段校验逻辑 |
| 流程变更 | 业务流程或操作步骤发生变化 | 工单指派流程增加审批环节 |
| 权限变更 | 角色权限或功能权限发生调整 | 新增"服务主管"角色 |
| 定期审查 | 每季度对现有文档进行准确性审查 | Q3 季度文档审查 |

---

## 2. 更新流程

文档更新遵循以下标准流程：

```
标记受影响文档 → 更新中文源文档 → 翻译为英文 → QA 检查 → 人工审校 → 发布上线
```

### 2.1 标记受影响文档

1. 根据产品变更内容，确定受影响的文档列表。
2. 在项目管理工具中创建文档更新任务，关联产品需求编号。
3. 标注每篇文档的变更类型（新增 / 修改 / 删除）。

### 2.2 更新中文源文档

1. 按照 `templates/` 目录下的文档模板编写或修改中文文档。
2. 确保文档 frontmatter 中的 `last_updated` 字段已更新。
3. 运行 Markdown 格式检查：
   ```bash
   npm run lint:md
   ```
4. 运行文档结构校验：
   ```bash
   python scripts/validate-structure.py
   ```

### 2.3 翻译为英文

1. 使用翻译脚本生成英文初稿：
   ```bash
   python scripts/translate.py --source docs/zh/<路径>.md --target docs/en/<路径>.md
   ```
2. 翻译脚本会自动引用 `terminology/crm-glossary.json` 中的术语表和 `scripts/prompts/` 下的风格规则。

### 2.4 QA 检查

1. 对翻译后的英文文档运行 QA 检查：
   ```bash
   python scripts/qa-check.py --file docs/en/<路径>.md
   ```
2. QA 检查项包括：
   - 术语一致性（与术语表对照）
   - 格式完整性（frontmatter、标题层级、表格结构）
   - 内容完整性（章节数量、步骤数量与中文源文档对比）
   - 风格合规性（语态、人称、句式）

### 2.5 人工审校

1. 英文审校人员对 QA 通过的文档进行人工审查。
2. 重点检查：
   - 技术准确性（操作步骤是否与产品一致）
   - 语言自然度（是否有翻译腔）
   - 上下文连贯性（与相关文档的链接和引用是否正确）
3. 审校完成后在文档 frontmatter 中标注审校状态。

### 2.6 发布上线

1. 本地构建验证：
   ```bash
   npm run docs:build
   ```
2. 本地预览确认：
   ```bash
   npm run docs:preview
   ```
3. 确认无误后，提交代码并合并到主分支。
4. CI/CD 流水线自动构建并部署到文档站点。

---

## 3. SLA（服务等级协议）

| 变更类型 | 文档更新时限 | 说明 |
|---------|------------|------|
| 重大功能上线 | 产品发布后 **5 个工作日**内 | 中英文文档同步上线 |
| UI 变更 / 流程变更 | 产品发布后 **5 个工作日**内 | 优先更新受影响的操作步骤和截图 |
| 术语变更 | 变更确认后 **3 个工作日**内 | 需同步更新术语表和所有引用该术语的文档 |
| 缺陷修复 | 修复上线后 **5 个工作日**内 | 仅更新受影响的文档 |
| 定期审查 | 每季度最后一个月完成 | 覆盖所有已发布文档 |

---

## 4. 职责分工

| 角色 | 职责 | 具体工作 |
|------|------|---------|
| 产品经理 | 内容来源 | 提供产品变更说明、确认文档内容的技术准确性、审批最终发布 |
| 技术写作 | 文档编写 | 编写和维护中文源文档、执行翻译脚本、处理 QA 问题 |
| 英文审校 | 语言审查 | 审校英文翻译质量、检查语言自然度和术语一致性 |
| 工程团队 | 工具与部署 | 维护翻译脚本和 QA 工具、维护 VitePress 站点配置、管理 CI/CD 流水线 |
| 项目经理 | 流程协调 | 跟踪文档更新任务进度、确保 SLA 达标、协调跨团队协作 |

---

## 5. 工具参考

### 5.1 翻译脚本 (`scripts/translate.py`)

将中文源文档翻译为英文。

```bash
# 翻译单篇文档
python scripts/translate.py --source docs/zh/getting-started/crm-overview.md --target docs/en/getting-started/crm-overview.md

# 批量翻译（翻译整个目录）
python scripts/translate.py --source-dir docs/zh/ --target-dir docs/en/
```

**依赖配置**：`scripts/config.yaml` 中配置 LLM API 密钥和模型参数。

### 5.2 QA 检查脚本 (`scripts/qa-check.py`)

对英文文档执行自动化质量检查。

```bash
# 检查单篇文档
python scripts/qa-check.py --file docs/en/getting-started/crm-overview.md

# 检查整个目录
python scripts/qa-check.py --dir docs/en/

# 生成 JSON 格式报告
python scripts/qa-check.py --dir docs/en/ --output qa-report.json
```

**检查规则**：定义在 `scripts/qa-rules.yaml` 中，可按需调整。

### 5.3 结构校验脚本 (`scripts/validate-structure.py`)

校验文档目录结构和 frontmatter 格式。

```bash
# 校验整个文档目录
python scripts/validate-structure.py

# 校验指定语言
python scripts/validate-structure.py --lang zh
python scripts/validate-structure.py --lang en
```

**校验项**：中英文目录结构一致性、frontmatter 必填字段、文件命名规范。

### 5.4 VitePress 站点命令

```bash
# 本地开发预览
npm run docs:dev

# 构建生产版本
npm run docs:build

# 预览构建结果
npm run docs:preview

# Markdown 格式检查
npm run lint:md
```

---

## 6. 目录结构约定

```
docs/
├── .vitepress/
│   └── config.ts          # VitePress 站点配置（含 i18n）
├── index.md               # 根首页（中文）
├── zh/                    # 中文文档（源语言）
│   ├── index.md           # 中文落地页
│   ├── getting-started/   # 快速入门
│   ├── sales/             # 销售管理
│   └── service/           # 服务管理
│       └── field-service/ # 现场服务
└── en/                    # 英文文档（翻译版本）
    ├── index.md           # 英文落地页
    ├── getting-started/   # Getting Started
    ├── sales/             # Sales
    └── service/           # Service
        └── field-service/ # Field Service
```

### 新增文档规范

1. **先创建中文版**：所有文档以中文为源语言，先在 `docs/zh/` 下创建。
2. **保持路径一致**：英文文档路径必须与中文文档路径一一对应。
3. **使用文档模板**：根据文档类型选择 `templates/` 下的对应模板（concept / task / reference / tutorial）。
4. **更新侧边栏**：新增文档后，在 `docs/.vitepress/config.ts` 中为中英文侧边栏分别添加导航项。
5. **更新术语表**：如果文档引入新术语，先在 `terminology/crm-glossary.json` 中添加术语条目。
