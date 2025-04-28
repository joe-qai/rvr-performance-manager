from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.core.cache import cache
import time
import logging
import inspect
import os

logger = logging.getLogger(__name__)

def log_message(level, message):
    # 创建日志条目
    log_entry = {
        'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
        'module1':inspect.currentframe().f_back.f_globals['__name__'], # 模块名
        'module': os.path.splitext(os.path.basename(inspect.currentframe().f_back.f_code.co_filename))[0],  # 只保留模块名
        'function':inspect.currentframe().f_back.f_code.co_name, # 函数名
        'file': os.path.basename(inspect.currentframe().f_back.f_code.co_filename),  # 文件名
        'line':inspect.currentframe().f_back.f_lineno, # 行号
        'level': level,
        'message': message
    }
    
    # 添加到缓存的历史日志
    logs = cache.get('recent_logs', [])
    logs.append(log_entry)
    
    cache.set('recent_logs', logs, timeout=7200)  # 设置2小时过期, 可以根据需要调整;不截取日志
    
    # 尝试发送到WebSocket
    try:
        channel_layer = get_channel_layer()
        if channel_layer is not None:
            # logger.info("发送WebSocket消息")
            async_to_sync(channel_layer.group_send)(
                'logs',
                {
                    'type': 'send.log',
                    'log': log_entry
                }
            )
        else:
            logger.warning("Channel layer不可用，无法发送WebSocket消息")
    except Exception as e:
        logger.error(f"发送WebSocket消息失败: {str(e)}")