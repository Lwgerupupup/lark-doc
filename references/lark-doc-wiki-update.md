
# docs +wiki-update（选择个人文档库文档并更新）

> **前置条件：** 先阅读 [`../lark-shared/SKILL.md`](../../lark-shared/SKILL.md) 了解认证、全局参数和安全规则。

在个人文档库中，通过标题关键词或序号定位文档，然后更新其内容。

需要的 scope: `wiki:node:retrieve`、`docx:document:write_only`

## 工作流

```
1. 调用 +wiki-list 逻辑，列出个人文档库所有文档
2. 用户通过以下方式指定目标文档：
   - 标题关键词（模糊匹配）
   - 列表序号（如 "第3篇"）
   - 直接提供 node_token 或 obj_token
3. 从列表中找到 obj_token（真实文档 token）
4. 调用 docs +update 更新文档内容
```

## 命令示例

```bash
# 先列出文档，找到 obj_token，再更新
lark-cli docs +update --doc <obj_token> --markdown "新内容..." --mode append
lark-cli docs +update --doc <obj_token> --markdown "覆盖内容..." --mode overwrite
```

## 完整流程

**Step 1：列出文档**

```bash
python3 /root/.claude/skills/lark-doc/scripts/wiki_list.py
```

脚本自动发现个人空间并输出带 `obj_token` 的文档列表，由 Agent 呈现给用户选择。

**Step 2：更新文档**

```bash
lark-cli docs +update --doc <obj_token> --markdown "新内容..." --mode append
```

## 用户交互规范

1. **先展示列表**，让用户通过序号或标题关键词指定文档
2. **多个模糊匹配**时，列出候选项让用户二次确认，不要猜测
3. **确认更新模式**（追加 / 覆盖），默认为追加（`--mode append`）
4. **更新前告知用户**即将修改的文档标题和操作方式，再执行

## 更新模式说明

| 模式 | 说明 |
|------|------|
| `append` | 在文档末尾追加内容（默认，安全） |
| `overwrite` | 清空并覆盖全部内容（**危险**，需二次确认） |
| `replace` | 替换指定内容块 |

## 所需权限

| scope | 用途 |
|-------|------|
| `wiki:node:retrieve` | 列出知识空间节点（获取 obj_token） |
| `docx:document:write_only` | 更新文档内容 |

## 参考

- [lark-doc-wiki-list](lark-doc-wiki-list.md) — 列出个人文档库
- [lark-doc-update](lark-doc-update.md) — 更新文档内容（完整参数说明）
- [lark-doc-fetch](lark-doc-fetch.md) — 获取文档内容（更新前可先读取）
- [lark-shared](../../lark-shared/SKILL.md) — 认证和全局参数
