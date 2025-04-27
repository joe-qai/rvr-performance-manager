import socket
import logging
from ApiManager.utils.log_console import log_message

logger = logging.getLogger("ApiManager")

class DeviceControllerBase:
    """
    设备控制器基类，封装通用TCP通信功能
    """
    def __init__(self, ip, port, encoding='utf-8', buffer_size=1024):
        self.server_ip = ip
        self.server_port = port
        self.encoding = encoding
        self.buffer_size = buffer_size
        self.socket = None

    def connect(self):
        """连接到设备"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.server_ip, self.server_port))
            log_message("INFO",f"已连接到设备: {self.server_ip}:{self.server_port}")
            return True
        except Exception as e:
            log_message("ERROR",f"设备：{self.server_ip}:{self.server_port},连接失败: {e}")
            return False

    def send_command(self, command):
        """发送指令并接收响应"""
        if not self.socket:
            log_message("ERROR",f"{self.server_ip}:{self.server_port} 未连接到设备，请先调用 connect() 方法连接")
            self.connect()
            self.connect()
            
        try:
            # 发送指令
            self.socket.sendall(command.encode(self.encoding))
            log_message("INFO",f"{self.server_ip} 已发送指令: {command.strip()}")
            # 接收响应
            response = self.socket.recv(self.buffer_size).decode(self.encoding)
            return response

        except Exception as e:
            log_message("ERROR",f"{self.server_ip},通信失败: {e}")
            return None

    def close(self):
        """关闭连接"""
        if self.socket:
            self.socket.close()
            log_message("INFO",f"{self.server_ip},连接已关闭!")