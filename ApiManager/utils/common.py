import requests
import json

from ApiManager.utils.log_console import log_message

DEBUG = False

def extract_bitrate(test_result,Direction="TX"):
    """
    从iperf3测试结果中提取Bitrate值
    """
    lines = test_result.strip().split('\n')
    separator_index = next((i for i, line in enumerate(lines) if '- - - - - - - - - - - - - - - - - - - - - - - - -' in line), None)
    last_three = lines[separator_index + 1:separator_index + 4] if separator_index is not None else lines[-3:]

    # log_message("INFO",f"iperf3测试结果(切割线后的最后三行):{last_three}")
    for line in last_three:
        # 提取Bitrate值
        parts = line.split()
        # 提取receiver对应的Bitrate值
        if "receiver" in line and Direction.upper()=="RX":
            parts = line.split()
            if len(parts) > 6:
                bitrate = parts[6]
                log_message("INFO",f"Receiver Bitrate: {bitrate}")
                return float(bitrate)
        if "sender" in line and Direction.upper()=="TX":
            parts = line.split()
            if len(parts) > 6:
                bitrate = parts[6]
                log_message("INFO",f"sender Bitrate: {bitrate}")
                return float(bitrate)
    return 0


def send_feishu_notification(webhook_url, message, report_url):
    headers = {
        'Content-Type': 'application/json'
    }
    # 使用Markdown格式创建可点击链接
    payload_message = {
        "msg_type": "interactive",
        "card": {
            "config": {
                "wide_screen_mode": True,
                "enable_forward": True,
                "update_multi": True
            },
            "header": {
                "template": "default",
                "title": {
                    "content": "【接口自动化简报】",
                    "tag": "plain_text"
                }
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "content": "411个用例通过，0个用例失败，0个用例阻塞",
                        "tag": "lark_md"
                    },
                    "actions": None
                },
                {
                    "tag": "action",
                    "text": None,
                    "actions": [
                        {
                            "tag": "button",
                            "text": {
                                "content": "查看详细测试报告",
                                "tag": "plain_text"
                            },
                            "type": "primary",
                            "url": report_url
                        }
                    ]
                }
            ]
        },
        "content": message
    }

    response = requests.post(webhook_url, headers=headers, data=json.dumps(payload_message))
    if response.status_code == 200:
        log_message("INFO",f"消息发送成功")
    else:
        log_message("ERROR",f"消息发送失败，状态码: {response.status_code}")


if __name__ == "__main__":
    # 替换为您的飞书Webhook URL
    webhook_url = "https://open.feishu.cn/open-apis/bot/v2/hook/3faa4e5b-b18b-4e91-9467-5e55f0d69883"
    # 要发送的消息内容
    message = "这是一个测试消息"
    # 替换为您的HTML报告的URL
    report_url = "https://test-lku-ats.lockin.com/prod/1744189945.html"
    send_feishu_notification(webhook_url, message, report_url)