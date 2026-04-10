#!/usr/bin/env python3
"""列出飞书个人文档库（或指定知识空间）下的所有文档节点。"""

import argparse
import json
import os
import glob
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

CONFIG_PATH = os.path.expanduser("~/.config/lark-wiki-list.json")


def _load_key():
    with open(os.path.expanduser("~/.local/share/lark-cli/master.key"), "rb") as f:
        return f.read()


def _decrypt(key, path):
    with open(path, "rb") as f:
        data = f.read()
    return AESGCM(key).decrypt(data[:12], data[12:], None)


def _refresh_token(token_data, key):
    """用 refresh_token 静默换取新 access_token，更新本地 enc 文件。"""
    app_id = token_data["appId"]
    secret_path = os.path.expanduser(f"~/.local/share/lark-cli/appsecret_{app_id}.enc")
    app_secret = _decrypt(key, secret_path).decode()

    body = json.dumps({
        "grant_type": "refresh_token",
        "refresh_token": token_data["refreshToken"],
        "client_id": app_id,
        "client_secret": app_secret,
    }).encode()

    req = urllib.request.Request(
        "https://open.feishu.cn/open-apis/authen/v2/oauth/token",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())

    if "error" in result:
        raise RuntimeError(f"Token 刷新失败: {result.get('error_description', result.get('error'))}")

    # 用新 token 更新 token_data（响应字段在顶层，无 data 包裹）
    token_data["accessToken"] = result["access_token"]
    token_data["expiresAt"] = int(time.time()) + result["expires_in"]
    token_data["refreshToken"] = result["refresh_token"]
    token_data["refreshExpiresAt"] = int(time.time()) + result["refresh_expires_in"]

    # 写回加密文件
    enc_files = glob.glob(os.path.expanduser("~/.local/share/lark-cli/cli_*.enc"))
    enc_file = max(enc_files, key=os.path.getmtime)
    aesgcm = AESGCM(key)
    nonce = os.urandom(12)
    encrypted = nonce + aesgcm.encrypt(nonce, json.dumps(token_data).encode(), None)
    with open(enc_file, "wb") as f:
        f.write(encrypted)

    return token_data["accessToken"]


def decrypt_token():
    key = _load_key()

    enc_files = glob.glob(os.path.expanduser("~/.local/share/lark-cli/cli_*.enc"))
    if not enc_files:
        raise FileNotFoundError("未找到 lark-cli token 文件，请先执行 lark-cli auth login")
    enc_file = max(enc_files, key=os.path.getmtime)

    token_data = json.loads(_decrypt(key, enc_file))

    expires_at = token_data.get("expiresAt", 0)
    if int(time.time()) >= expires_at - 60:
        print("Token 已过期，正在静默刷新...", file=sys.stderr)
        try:
            return _refresh_token(token_data, key)
        except Exception as e:
            print(f"静默刷新失败（{e}），请执行 lark-cli auth login 重新授权", file=sys.stderr)
            sys.exit(2)

    return token_data["accessToken"]


def load_cached_space_id():
    """从配置文件读取已缓存的 space_id。"""
    if not os.path.exists(CONFIG_PATH):
        return None
    with open(CONFIG_PATH) as f:
        return json.load(f).get("space_id")


def save_space_id(space_id):
    """将 space_id 写入配置文件。"""
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump({"space_id": space_id}, f)


def discover_personal_space_id(access_token):
    """通过搜索 API 自动发现个人空间 ID。"""
    # 搜索任意内容，获取包含 space_id 的节点列表
    url = "https://open.feishu.cn/open-apis/wiki/v2/nodes/search"
    body = json.dumps({"query": "的", "page_size": 10}).encode()
    req = urllib.request.Request(url, data=body, headers={
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    })
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())

    if result.get("code") != 0:
        raise RuntimeError(f"搜索失败: {result.get('msg')}")

    items = result.get("data", {}).get("items", [])
    # 收集唯一 space_id（保序去重）
    seen = set()
    space_ids = [item["space_id"] for item in items
                 if item.get("space_id") and not seen.add(item["space_id"])]

    # 逐个查询 space 详情，找 space_type == "my_space"
    for space_id in space_ids:
        space_url = f"https://open.feishu.cn/open-apis/wiki/v2/spaces/{space_id}"
        req = urllib.request.Request(space_url, headers={"Authorization": f"Bearer {access_token}"})
        try:
            with urllib.request.urlopen(req) as resp:
                space_result = json.loads(resp.read())
            if space_result.get("data", {}).get("space", {}).get("space_type") == "my_library":
                return space_id
        except Exception:
            continue

    raise RuntimeError("未能自动发现个人空间，请使用 --space-id 手动指定")


def resolve_space_id(access_token, space_id_arg):
    """按优先级确定 space_id：命令行参数 > 配置缓存 > 自动发现。"""
    if space_id_arg:
        return space_id_arg

    cached = load_cached_space_id()
    if cached:
        return cached

    print("首次运行，正在自动发现个人文档库...", file=sys.stderr)
    space_id = discover_personal_space_id(access_token)
    save_space_id(space_id)
    print(f"已缓存 space_id: {space_id}", file=sys.stderr)
    return space_id


def list_nodes(access_token, space_id, page_size, page_token=None, parent_node_token=None):
    params = f"page_size={page_size}"
    if page_token:
        params += f"&page_token={page_token}"
    if parent_node_token:
        params += f"&parent_node_token={parent_node_token}"

    url = f"https://open.feishu.cn/open-apis/wiki/v2/spaces/{space_id}/nodes?{params}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    })

    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def format_output(items, has_more):
    items_sorted = sorted(items, key=lambda x: int(x.get("obj_edit_time", "0")), reverse=True)

    print(f"共 {len(items_sorted)} 篇文档：\n")
    for i, item in enumerate(items_sorted, 1):
        title = item.get("title") or "（无标题）"
        node_token = item.get("node_token", "")
        obj_token = item.get("obj_token", "")
        obj_type = item.get("obj_type", "")
        edit_time = item.get("obj_edit_time", "")
        edit_date = datetime.fromtimestamp(int(edit_time)).strftime("%Y-%m-%d") if edit_time else "未知"

        print(f"{i:2}. {title}")
        print(f"    node_token: {node_token}")
        print(f"    obj_token:  {obj_token}")
        print(f"    类型: {obj_type} | 最后编辑: {edit_date}")
        print()

    if has_more:
        print("⚠️  还有更多文档，如需继续翻页请使用 --page-token 参数。")



def main():
    parser = argparse.ArgumentParser(description="列出飞书个人文档库节点")
    parser.add_argument("--space-id", default=None, help="知识空间 ID（默认自动获取个人文档库）")
    parser.add_argument("--page-size", type=int, default=50, help="每页条数")
    parser.add_argument("--page-token", default=None, help="翻页标记")
    parser.add_argument("--parent-node-token", default=None, help="列出指定节点下的子节点")
    parser.add_argument("--reset", action="store_true", help="清除缓存的 space_id，重新初始化")
    args = parser.parse_args()

    if args.reset and os.path.exists(CONFIG_PATH):
        os.remove(CONFIG_PATH)
        print("已清除缓存，下次运行将重新初始化。", file=sys.stderr)
        return

    access_token = decrypt_token()
    space_id = resolve_space_id(access_token, args.space_id)
    try:
        result = list_nodes(access_token, space_id, args.page_size, args.page_token, args.parent_node_token)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("Token 已失效，正在静默刷新...", file=sys.stderr)
            try:
                key = _load_key()
                enc_file = max(glob.glob(os.path.expanduser("~/.local/share/lark-cli/cli_*.enc")), key=os.path.getmtime)
                token_data = json.loads(_decrypt(key, enc_file))
                access_token = _refresh_token(token_data, key)
                result = list_nodes(access_token, space_id, args.page_size, args.page_token, args.parent_node_token)
            except Exception as refresh_err:
                print(f"静默刷新失败（{refresh_err}），请执行 lark-cli auth login 重新授权", file=sys.stderr)
                sys.exit(2)
        else:
            raise

    if result.get("code") != 0:
        print(f"Error {result.get('code')}: {result.get('msg')}")
        return

    items = result["data"]["items"]
    has_more = result["data"].get("has_more", False)
    format_output(items, has_more)


if __name__ == "__main__":
    main()
