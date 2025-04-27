from .DeviceControllerBase import DeviceControllerBase
from RVRPerformanceManager.settings import DEVICE_CONFIG

class RFMatrixController(DeviceControllerBase):
    """
    射频矩阵控制器类，继承自DeviceControllerBase
    """
    def set_attenuation(self, command):
        """设置通道衰减"""
        command = f"{command}\r\n"
        return self.send_command(command)

    def read_attenuation(self, channel):
        """读取通道衰减"""
        command = f"RA{channel:03d}\r\n"
        return self.send_command(command)

    def read_all(self):
        """读取所有通道衰减"""
        return self.send_command("LIST\r\n")

def control_rfmatrix():
    config = DEVICE_CONFIG['rfmatrix']
    controller = RFMatrixController(config['ip'], config['port'])
    
    if controller.connect():
        try:
            user_input = input("请输入指令 (格式: SA001 105, 输入 exit 退出): ")
            # 设置衰减示例
            controller.set_attenuation(user_input)
            # 读取所有通道示例
            print(controller.read_all())
            
        finally:
            controller.close()

if __name__ == "__main__":
    control_rfmatrix()