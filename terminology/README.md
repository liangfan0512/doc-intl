# CRM 双语术语数据库

本目录包含 CRM 用户手册国际化项目的核心术语数据库。

## 文件说明

| 文件 | 说明 |
|------|------|
| `crm-glossary.json` | 主术语数据库，包含所有 CRM 双语术语 |

## 术语分层体系

术语按使用场景和重要性分为三个层级：

### Tier 1 — CRM 对象（~40 个）

CRM 系统中的核心数据对象名称，如 Lead/线索、Contact/联系人、Account/客户、Opportunity/商机。这些术语在产品 UI 中作为模块名、导航标签和对象名出现，**必须与产品 UI 保持完全一致**。

### Tier 2 — 销售与服务流程（~60 个）

业务流程中的专业术语，如 Pipeline/销售管道、Closed Won/赢单、SLA/服务级别协议。这些术语在文档的概念说明和流程描述中频繁出现，需要保持行业标准用法。

### Tier 3 — UI 动作与系统消息（~60 个）

用户界面操作动词和系统反馈消息，如 Click/点击、Save/保存、Loading/加载中。这些术语在任务主题的操作步骤中大量使用，需要保持一致的翻译。

## 术语条目结构

每条术语包含以下字段：

```json
{
  "en_term": "Lead",
  "zh_term": "线索",
  "tier": 1,
  "definition": "An unqualified prospect that has shown initial interest...",
  "context": "Used as a CRM object name in the Sales module",
  "prohibited": ["潜在客户 (when referring to this specific CRM object)"],
  "source": "product_ui"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `en_term` | string | 英文术语（权威翻译） |
| `zh_term` | string | 中文术语（权威翻译） |
| `tier` | number | 术语层级（1/2/3） |
| `definition` | string | 术语定义（英文） |
| `context` | string | 使用上下文说明 |
| `prohibited` | array | 禁用的替代翻译及原因 |
| `source` | string | 术语来源：`product_ui` / `salesforce_standard` / `custom` |

## 术语来源优先级

1. **product_ui** — 产品英文 UI 中的实际标签（最高优先级）
2. **salesforce_standard** — Salesforce 行业标准术语
3. **custom** — 项目自定义术语

当产品 UI 术语与行业标准不一致时，以产品 UI 为准。

## 维护指南

### 新增术语

1. 确认术语不在现有数据库中（检查 `en_term` 唯一性）
2. 确定术语层级（Tier 1/2/3）
3. 填写全部 6 个必填字段
4. 如有禁用替代词，在 `prohibited` 数组中注明
5. 运行 JSON 格式验证确认文件合法

### 修改术语

1. 记录修改原因（来自审校反馈 / UI 变更 / 标准更新）
2. 更新相关字段
3. 检查所有已发布文档中该术语的使用是否需要同步更新

### 验证命令

```bash
# 验证 JSON 格式和术语数量
python3 -c "import json; d=json.load(open('terminology/crm-glossary.json')); print(f'Terms: {len(d)}'); assert len(d)>=150"

# 验证所有必填字段
python3 -c "
import json
d = json.load(open('terminology/crm-glossary.json'))
required = {'en_term','zh_term','tier','definition','context','prohibited','source'}
assert all(required <= set(t.keys()) for t in d), 'Missing fields!'
print('All entries valid')
"
```
