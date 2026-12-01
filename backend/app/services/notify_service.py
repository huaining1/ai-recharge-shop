import logging
from dataclasses import dataclass
import httpx

from app.config import Settings
from app.models import ShopSetting

logger = logging.getLogger(__name__)


@dataclass
class EffectivePushConfig:
    provider: str
    wxpusher_app_token: str
    wxpusher_uid: str
    serverchan_sendkey: str
    wecom_webhook_url: str
    admin_base_url: str


def resolve_push_config(setting: ShopSetting, env_settings: Settings) -> EffectivePushConfig:
    """Merge DB-saved push settings with .env fallback."""
    cfg = setting.push_config or {}
    provider = (setting.push_provider or "none").strip().lower()
    if provider == "none" and env_settings.PUSH_PROVIDER != "none":
        provider = env_settings.PUSH_PROVIDER.strip().lower()

    return EffectivePushConfig(
        provider=provider,
        wxpusher_app_token=(cfg.get("wxpusher_app_token") or env_settings.WXPUSHER_APP_TOKEN).strip(),
        wxpusher_uid=(cfg.get("wxpusher_uid") or env_settings.WXPUSHER_UID).strip(),
        serverchan_sendkey=(cfg.get("serverchan_sendkey") or env_settings.SERVERCHAN_SENDKEY).strip(),
        wecom_webhook_url=(cfg.get("wecom_webhook_url") or env_settings.WECOM_WEBHOOK_URL).strip(),
        admin_base_url=(cfg.get("admin_base_url") or env_settings.ADMIN_BASE_URL).strip(),
    )


async def send_wechat_notification(
    config: EffectivePushConfig,
    title: str,
    markdown_body: str,
    summary: str = "",
) -> tuple[bool, str]:
    """Dispatch notification via configured WeChat push channel."""
    provider = config.provider
    if provider in ("", "none"):
        return False, "未启用微信推送（当前渠道为 none）"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            if provider == "wxpusher":
                if not config.wxpusher_app_token or not config.wxpusher_uid:
                    return False, "WxPusher 缺少 appToken 或 UID"
                uids = [u.strip() for u in config.wxpusher_uid.replace("，", ",").split(",") if u.strip()]
                payload = {
                    "appToken": config.wxpusher_app_token,
                    "content": f"### {title}\n\n{markdown_body}",
                    "summary": (summary or title)[:95],
                    "contentType": 3,
                    "uids": uids,
                }
                if config.admin_base_url:
                    payload["url"] = config.admin_base_url
                resp = await client.post("https://wxpusher.zjiecode.com/api/send/message", json=payload)
                data = resp.json()
                if resp.status_code == 200 and data.get("code") == 1000:
                    return True, "WxPusher 推送成功"
                return False, f"WxPusher 推送失败：{data.get('msg') or resp.text}"

            if provider == "serverchan":
                if not config.serverchan_sendkey:
                    return False, "Server酱缺少 SendKey"
                url = f"https://sctapi.push.qq.com/{config.serverchan_sendkey}.send"
                resp = await client.post(url, data={"title": title, "desp": markdown_body})
                data = resp.json()
                if resp.status_code == 200 and data.get("code") == 0:
                    return True, "Server酱推送成功"
                return False, f"Server酱推送失败：{data.get('message') or resp.text}"

            if provider == "wecom":
                if not config.wecom_webhook_url:
                    return False, "企业微信机器人缺少 Webhook URL"
                payload = {
                    "msgtype": "markdown",
                    "markdown": {
                        "content": f"### {title}\n{markdown_body}",
                    },
                }
                resp = await client.post(config.wecom_webhook_url, json=payload)
                data = resp.json()
                if resp.status_code == 200 and data.get("errcode") == 0:
                    return True, "企业微信机器人推送成功"
                return False, f"企业微信推送失败：{data.get('errmsg') or resp.text}"

            return False, f"不支持的推送渠道：{provider}"
    except Exception as exc:
        logger.exception("WeChat push notification failed")
        return False, f"网络或请求异常：{exc}"


async def notify_new_order_async(
    config: EffectivePushConfig,
    order_no: str,
    product_name: str,
    quantity: int,
    total_price_yuan: float,
    payment_method: str,
    trade_no: str,
    ahead_count: int,
    contact_info: str,
    agent_label: str = "",
    cost_yuan: float | None = None,
) -> None:
    """Background task wrapper so push failures never break order submission."""
    if config.provider in ("", "none"):
        return

    pay_label = "支付宝" if payment_method == "alipay" else "微信支付"
    source_prefix = f"[{agent_label}] " if agent_label else ""
    title = f"新订单提醒：{source_prefix}{product_name} x{quantity}（¥{total_price_yuan:.2f}）"
    lines = [
        f"- **订单号**：`{order_no}`",
        f"- **商品**：{product_name} x {quantity}",
        f"- **客户实付**：¥{total_price_yuan:.2f}（{pay_label}）",
        f"- **转账单号**：`{trade_no}`",
        f"- **当前排位**：前方还有 **{ahead_count}** 单待处理",
    ]
    if agent_label:
        # 代理分站订单额外提示代理来源与总站结算成本
        cost_note = f"（总站结算成本 ¥{cost_yuan:.2f}）" if cost_yuan is not None else ""
        lines.insert(1, f"- **订单来源**：代理分站【{agent_label}】{cost_note}")
    if contact_info:
        lines.append(f"- **联系方式**：{contact_info}")
    if config.admin_base_url:
        lines.append(f"- **后台处理**：[点击进入订单工作台]({config.admin_base_url})")

    ok, msg = await send_wechat_notification(
        config=config,
        title=title,
        markdown_body="\n".join(lines),
        summary=f"{product_name} ¥{total_price_yuan:.2f}，前方{ahead_count}单",
    )
    if not ok:
        logger.warning("New order push failed for %s: %s", order_no, msg)
