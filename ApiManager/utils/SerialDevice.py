import serial
import serial.tools.list_ports
import os
import time
import logging
import socket
import platform
import struct
import subprocess
from pathlib import Path
from .common import extract_bitrate

BASE_DIR = Path(__file__).resolve().parent.parent


from .log_console import log_message

logger = logging.getLogger('ApiManager')

iperf_client = os.path.join(BASE_DIR.parent,'logs','serial_responses.log')


class SerialDevice:
    """
    串口设备控制器类，封装串口通信和指令发送
    """
    def __init__(self, port, baudrate=115200, timeout=30):
        self.port = port #  or self.get_com_ports()
        self.baudrate = baudrate
        self.timeout = timeout
        self.serial_conn = None
        self.output_text  = ""  # 收集输出文本

    @staticmethod
    def get_com_ports():
        """获取当前可用的COM端口列表"""
        try:
        # 获取所有可用的COM口
            com_ports = serial.tools.list_ports.comports()
            ports = [port.device for port in com_ports]
            log_message("INFO",f"检测到的COM端口: {ports}")
            return ports[0]
        except Exception as e:
            # 如果获取失败，返回错误信息
            logger.warning(f"获取COM口失败: {str(e)}")
            log_message("ERROR",f"获取COM口失败: {str(e)}")
            return None

    @staticmethod
    def get_local_ip():
        """获取本地IP地址"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except Exception as e:
            logger.warning(f"获取本地IP失败: {str(e)}")
            log_message("ERROR",f"获取本地IP失败: {str(e)}")
            return None

    @staticmethod
    def get_default_gateway():
        """获取默认网关地址"""
        try:
            # Windows系统
            if platform.system() == "Windows":
                result = subprocess.check_output(["route", "print", "0.0.0.0"], 
                                               stderr=subprocess.STDOUT).decode('gbk')
                for line in result.split('\n'):
                    if "0.0.0.0" in line and len(line.split()) > 2:
                        return line.split()[2]
            
            # Linux/Mac系统
            else:
                with open("/proc/net/route") as f:
                    for line in f:
                        fields = line.strip().split()
                        if fields[1] == '00000000':
                            return socket.inet_ntoa(struct.pack("<L", int(fields[2], 16)))
        
        except Exception as e:
            log_message("INFO",f"获取网关地址失败: {e}")
        
        return None

    def connect(self):
        """连接串口设备"""
        try:
            self.serial_conn = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout
            )
            if self.serial_conn.is_open:
                logger.info(f"串口 {self.port} 已打开，波特率: {self.baudrate}")
                log_message("INFO",f"串口 {self.port} 已打开，波特率: {self.baudrate}")
                return True
        except Exception as e:
            logger.warning(f"连接串口 {self.port} 失败: {str(e)}")
            log_message("ERROR",f"连接串口 {self.port} 失败: {str(e)}")
        return False

    def login(self, username="root", password="password"):
        """自动登录设备"""
        self.send_command('\r\n')  # 触发设备响应
        initial_data = self.receive_response()
        
        if "login:" in initial_data:
            self.send_command(f"{username}\n")
            response = self.receive_response(timeout=1)
            
            if "Hello" in response:
                logger.info(f"{username} 已登录成功!")
                log_message("INFO",f"{username} 已登录成功!")
                return True
            else:
                logger.warning("登录失败")
                log_message("ERROR","登录失败")
                return False
        else:
            logger.info("无需登录")
            log_message("INFO","无需登录")
        return True

    def send_command(self, command):
        """发送指令到串口设备"""
        if not self.serial_conn:
            logger.warning("未连接到设备")
            log_message("ERROR",f"串口 {self.port} 未连接到设备~")
            retries = 0 
            max_retries = 3
            while retries < max_retries:
                log_message("WARNING",f"{self.port}设备连接失败；尝试重连{retries+1}/{max_retries}次")
                time.sleep(2)
                res = self.connect()
                if res:
                    log_message("INFO",f"{self.port} 设备重新连接成功~")
                    break
                retries+=1
            raise Exception(f"串口 {self.port} 连接设备失败~")
        
        try:
            self.serial_conn.write(command.encode())
            logger.info(f"已发送指令: {command.strip()}")
            log_message("INFO",f"{self.port} 已发送指令: {command.strip()}")
        except Exception as e:
            logger.warning(f"发送指令失败: {str(e)}")
            log_message("ERROR",f"{self.port} 发送失败: {str(e)}")

    def get_bitrate_with_retry(self,command,direction,max_retries=3, retry_interval=1):
        """
        通用bitrate重试机制，每次重试都重新发送命令
        :param send_cmd_func: 发送命令并返回响应的函数
        :param extract_func: 从响应中提取bitrate的函数
        :param max_retries: 最大重试次数
        :param retry_interval: 重试间隔秒数
        :return: 最终bitrate
        """
        bitrate = None
        for attempt in range(1, max_retries + 1):
            self.send_command(command+"\r\n")
            time.sleep(2)
            result = self.receive_response()
            bitrate = 0 if result == "error" else extract_bitrate(result,direction)
            if bitrate != 0:
                return bitrate
            log_message("WARNING", f"bitrate为0，正在重试第{attempt}次...")
            time.sleep(retry_interval)
        return bitrate  # 最后一次的bitrate（可能为0）

    def receive_response(self, timeout=30):
        """接收设备响应
        Args:
            timeout: 超时时间(秒)，默认30秒
        """
        if not self.serial_conn:
            return "error"

        # 每次测试前清空日志
        with open(iperf_client, 'w', encoding='utf-8'):
            pass

        response = ""
        start_time = time.time()
        
        with open(iperf_client, 'a', encoding='utf-8') as f:
            while True:
                # 检查是否超时
                if time.time() - start_time > timeout:
                    print(f"接收响应超时({timeout}秒)")
                    return "error"
                if self.serial_conn.in_waiting > 0:
                    data = self.serial_conn.read(self.serial_conn.in_waiting).decode(errors='ignore')
                    response += data
                    f.write(f"{data}\n")
                    if "iperf Done." in response:
                        break
                    if "login:" in response:
                        break
                    if "root@Zeratul:~" in response:
                        break
                    if "error" in response:
                        return "error"
                time.sleep(0.1)
        self.output_text = response
        return response

    def run_iperf_test(self, server_ip=None):
        """执行iperf3测试"""
        server_ip = server_ip or self.get_local_ip()
        if not server_ip:
            logger.warning("无法获取服务器IP")
            log_message("ERROR","无法获取服务器IP")
            return
            
        self.send_command(f'iperf3 -c {server_ip} -i 1 -p 5201 -f m\r\n')
        test_result = self.receive_response()
        # 提取最后两行结果
        lines = test_result.strip().split('\n')
        separator_index = next((i for i, line in enumerate(lines) if '- - - - - - - - - - - - - - - - - - - - - - - - -' in line), None)
        last_three = lines[separator_index + 1:separator_index + 4] if separator_index is not None else lines[-3:]
        logger.info(f"iperf3测试结果(最后三行): {last_three}")
        for line in last_three:
            # 提取Bitrate值
            parts = line.split()
            # 提取receiver对应的Bitrate值
            if "receiver" in line:
                parts = line.split()
                if len(parts) > 6:
                    bitrate = parts[6]
                    logger.info(f"Receiver Bitrate: {bitrate}")
            if "sender" in line:
                parts = line.split()
                if len(parts) > 6:
                    bitrate = parts[6]
                    logger.info(f"sender Bitrate: {bitrate}")
        logger.info(f"iperf3测试结果(最后三行): {last_three}")
        for line in last_three:
            log_message("INFO",f"iperf3测试结果(最后三行): {line}")

    def close(self):
        """关闭串口连接"""
        if self.serial_conn and self.serial_conn.is_open:
            self.serial_conn.close()
            logger.info(f"串口 {self.port} 已关闭")

def main():
    # 创建串口设备控制器
    device = SerialDevice(port=None,baudrate=115200, timeout=1)
    
    if not device.connect():
        return
        
    try:
        # 自动登录
        if not device.login():
            return
        
        # 执行iperf测试
        device.run_iperf_test()
        
        # 打印收集的所有输出文本
        log_message("INFO",f"完整输出记录: {device.output_text}")
        
    finally:
        device.close()

if __name__ == "__main__":
    # 测试获取COM端口
    # print(f"检测到的COM端口: {SerialDevice.get_com_ports()}")
    print(f"检测到的本地IP: {SerialDevice.get_local_ip()}")
    print(f"获取路由网关ip：{SerialDevice.get_default_gateway()}")

    # 运行主程序
    # main()
    pass