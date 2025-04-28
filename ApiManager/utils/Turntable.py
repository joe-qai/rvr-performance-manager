from .DeviceControllerBase import DeviceControllerBase
from RVRPerformanceManager.settings import DEVICE_CONFIG
from .log_console import log_message
import logging

logger = logging.getLogger('ApiManager')

class TurntableController(DeviceControllerBase):
    """
    转台控制器类，继承自DeviceControllerBase
    """
    def __init__(self, ip, port):
        super().__init__(ip, port, buffer_size=10240)

    def set_angle(self, channel, angle):
        """设置转台角度"""
        command = f"SA{channel:03d} {angle:03d}\r\n"
        log_message("INFO",f"发送转台角度命令：{command}")
        return self.send_command(command)

    def read_angle(self):
        """读取当前角度"""
        return self.send_command("RA\r\n")

def main():
    # 创建转台控制器实例
    controller = TurntableController("192.168.1.101", 4001)
    
    if not controller.connect():
        return

    try:
        while True:
            # 用户输入指令
            user_input = input("请输入指令 (格式: SA001 020 或 RA, 输入 exit 退出): ")

            if user_input.lower() == "exit":
                break

            # 处理指令
            if user_input.startswith("SA"):
                # 检查输入格式
                parts = user_input.split()
                if len(parts) != 2 or len(parts[0]) != 5 or not parts[1].isdigit():
                    log_message("ERROR","输入格式错误，正确格式为: SA001 020")
                    continue
                
                # 发送设置角度指令
                response1 = controller.send_command(f"{user_input}\r\n")
                log_message("INFO",f"发送SA指令返回结果:{response1}")
            else:
                log_message("ERROR","无效的指令格式，请重新输入")
                logger.warning("无效的指令格式，请重新输入")

    finally:
        controller.close()


def control_turntable():
    config = DEVICE_CONFIG['turntable']
    controller = TurntableController(config['ip'], config['port'])
    
    if controller.connect():
        try:
            # 用户输入指令
            user_input = input("请输入指令 (格式: SA001 020 或 RA, 输入 exit 退出): ")

            # 处理指令
            if user_input.startswith("SA"):
                # 检查输入格式
                parts = user_input.split()
                if len(parts) != 2 or len(parts[0]) != 5 or not parts[1].isdigit():
                    logger.warning("输入格式错误，正确格式为: SA001 020")
                    log_message("ERROR","输入格式错误，正确格式为: SA001 020")
        
                # 发送设置角度指令
                response1 = controller.send_command(f"{user_input}\r\n")
                logger.info(f"发送SA指令返回结果:{response1}")
                log_message("INFO",f"发送SA指令返回结果:{response1}")
            else:
                logger.warning("无效的指令格式，请重新输入")
                log_message("ERROR","无效的指令格式，请重新输入")
        finally:
            controller.close()
            
if __name__ == "__main__":
    # main()
    control_turntable()