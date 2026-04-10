
# docs +wiki-list（列出个人文档库）

> **前置条件：** 先阅读 [`../lark-shared/SKILL.md`](../../lark-shared/SKILL.md) 了解认证、全局参数和安全规则。

列出飞书个人文档库（或指定知识空间）下的所有文档节点。

由于 `lark-cli api` 对 `/wiki/v2/spaces/{space_id}/nodes` 路径存在内部路由限制（静默失败），本 shortcut 通过 **Python 直接解密本地 token + 调用飞书 HTTP API** 的方式实现。

需要的 scope: `wiki:node:retrieve`

## 实现方式

```bash
python3 /root/.claude/skills/lark-doc/scripts/wiki_list.py [options]
```

脚本位于 [`scripts/wiki_list.py`](../scripts/wiki_list.py)，直接调用即可，无需内嵌代码。

## 输出格式

整理为易读的文档列表：

```
共 N 篇文档：

 1. 测试文档
    node_token: PZwZwN7oPikOOGkoJyCc8bvtnod
    obj_token:  Krn8d9poUofKxzxmh16czpvHnig
    类型: docx | 最后编辑: 2026-01-15

 2. ******技术方案
    node_token: E1RnwjM7wiuTkmkbN23ckgfinAb
    obj_token:  OSVEdfPpHoUCnWxE74ocpXvfny5
    类型: docx | 最后编辑: 2025-10-31
```

- 按最后编辑时间**降序**排列（最近编辑的在前）
- 时间戳用 `datetime.fromtimestamp(int(ts))` 转换为可读日期
- 无标题文档显示为 `（无标题）`
- `has_more: true` 时提示用户还有更多，询问是否继续翻页

## 参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `space_id` | 知识空间 ID | `7592444362622192578`（个人文档库） |
| `page_size` | 每页条数 | `50` |
| `page_token` | 翻页标记 | 空（第一页） |
| `parent_node_token` | 列出指定节点下的子节点 | 空（列根目录） |

## 所需权限

| scope | 用途 |
|-------|------|
| `wiki:node:retrieve` | 列出知识空间节点 |

## 注意事项

- token 文件使用 **AES-GCM** 加密，nonce 为前 12 字节
- 个人文档库 space_id 可从任意已知文档的 `get_node` 返回值中获取（`space_id` 字段）
- token 过期时脚本自动用 refresh token 静默刷新，用户无感知。仅当 refresh token 也失效时（长期未使用），才需执行 `lark-cli auth login` 重新授权

## 参考

- [lark-doc-wiki-update](lark-doc-wiki-update.md) — 选择文档并更新内容
- [lark-doc-fetch](lark-doc-fetch.md) — 获取文档内容
- [lark-doc-update](lark-doc-update.md) — 更新文档内容
- [lark-shared](../../lark-shared/SKILL.md) — 认证和全局参数
