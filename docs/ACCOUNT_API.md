# 账号共享 API 文档

## 概述

账号共享 API 允许外部程序通过 HTTP 接口获取服务器上的 Gemini Business 账号凭据，用于远程调用 Gemini API。

所有接口需要通过 `Authorization` Header 传递 API Key 进行认证。

## 认证

在请求头中添加 API Key：

```
Authorization: Bearer 你的API_KEY
```

API Key 即服务器配置的 `API_KEY` 值（与 `/v1/chat/completions` 使用相同的 Key）。

## 接口列表

### 1. 获取所有可用账号

```
GET /api/accounts
```

返回所有未过期、未禁用的账号凭据。

**请求示例：**

```bash
curl -H "Authorization: Bearer your-api-key" \
     http://your-server:7860/api/accounts
```

**响应示例：**

```json
{
    "total": 3,
    "accounts": [
        {
            "account_id": "user1@gmail.com",
            "secure_c_ses": "AKO2Yq...",
            "host_c_oses": "AKO2Yq...",
            "csesidx": "abc123",
            "config_id": "config-xxx-yyy"
        },
        {
            "account_id": "user2@gmail.com",
            "secure_c_ses": "BPR3Zr...",
            "host_c_oses": "",
            "csesidx": "def456",
            "config_id": "config-xxx-yyy"
        }
    ]
}
```

**响应字段说明：**

| 字段 | 类型 | 说明 |
|------|------|------|
| `total` | int | 可用账号总数 |
| `accounts` | array | 账号列表 |
| `accounts[].account_id` | string | 账号标识 |
| `accounts[].secure_c_ses` | string | `__Secure-C_SES` cookie 值 |
| `accounts[].host_c_oses` | string | `__Host-C_OSES` cookie 值（可能为空） |
| `accounts[].csesidx` | string | csesidx 标识 |
| `accounts[].config_id` | string | Gemini API configId |

**过滤规则：**
- 已过期的账号不返回
- 被手动禁用的账号不返回

---

### 2. 随机获取一个可用账号

```
GET /api/accounts/random
```

随机返回一个当前可用（未过期、未禁用、未冷却）的账号。适用于简单的负载均衡场景。

**请求示例：**

```bash
curl -H "Authorization: Bearer your-api-key" \
     http://your-server:7860/api/accounts/random
```

**响应示例：**

```json
{
    "account": {
        "account_id": "user1@gmail.com",
        "secure_c_ses": "AKO2Yq...",
        "host_c_oses": "AKO2Yq...",
        "csesidx": "abc123",
        "config_id": "config-xxx-yyy"
    }
}
```

**过滤规则：**
- 已过期的账号不返回
- 被手动禁用的账号不返回
- 正在冷却中的账号不返回

**错误响应：**

当没有可用账号时返回 503：

```json
{
    "detail": "No available accounts"
}
```

---

## 错误码

| 状态码 | 说明 |
|--------|------|
| 200 | 成功 |
| 401 | API Key 无效或缺失 |
| 403 | 认证失败 |
| 503 | 没有可用账号 |

## 使用示例

### Python（使用 gemini_client SDK）

```python
import asyncio
from gemini_client import GeminiClient

async def main():
    # 从服务器获取一个随机账号
    client = await GeminiClient.from_server(
        server_url="http://your-server:7860",
        api_key="your-api-key",
    )

    async with client:
        response = await client.chat("你好")
        print(response.text)

asyncio.run(main())
```

### Python（使用 requests）

```python
import requests

# 获取所有账号
resp = requests.get(
    "http://your-server:7860/api/accounts",
    headers={"Authorization": "Bearer your-api-key"},
)
accounts = resp.json()["accounts"]
print(f"共 {len(accounts)} 个可用账号")

# 获取随机账号
resp = requests.get(
    "http://your-server:7860/api/accounts/random",
    headers={"Authorization": "Bearer your-api-key"},
)
account = resp.json()["account"]
print(f"获取到账号: {account['account_id']}")
print(f"csesidx: {account['csesidx']}")
print(f"config_id: {account['config_id']}")
```

### curl

```bash
# 获取所有可用账号
curl -s -H "Authorization: Bearer your-api-key" \
     http://your-server:7860/api/accounts | python -m json.tool

# 获取随机账号
curl -s -H "Authorization: Bearer your-api-key" \
     http://your-server:7860/api/accounts/random | python -m json.tool
```

## 安全提示

- 账号凭据包含敏感的 cookie 信息，请确保 API Key 不泄露
- 建议在内网环境或通过 HTTPS 使用此接口
- 如不需要此功能，可在 `main.py` 中注释掉 `api_accounts_router` 的注册
