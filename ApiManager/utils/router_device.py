from ApiManager.utils.log_console import log_message
import telnetlib
import time


def modify_wifi_channel(ip="192.168.31.1", username="root", password="b3515add", channel=11):
    """通过Telnet连接路由器并修改WiFi信道"""
    tn = None
    try:
        # 连接Telnet
        tn = telnetlib.Telnet(ip)
        
        # 登录
        tn.read_until(b"login")
        tn.write(username.encode('ascii') + b"\n")
        tn.read_until(b"Password")
        tn.write(password.encode('ascii') + b"\n")
        
        # 等待登录成功
        tn.read_until(b"root@XiaoQiang")
        
        # 修改信道
        tn.write(b"iwconfig wl1 channel " + str(channel).encode('ascii') + b"\n")
        time.sleep(1)  # 等待命令执行
        
        # 检查当前信道
        tn.write(b"iw dev wl1 info\n")
        time.sleep(1)
        response = tn.read_very_eager().decode('ascii')
        
        log_message("INFO",f"当前信道信息:\n{response}")
        if f"channel {channel}" in response:
            return True
        
    except Exception as e:
        log_message("ERROR", f"ip:{ip},修改信道失败: {e}")
        raise Exception(f"修改信道失败:{e}")
    finally:
        if tn is not None:
            tn.close()


def modify_wifi_channel_via_config(ip="192.168.31.1", username="root", password="b3515add", channel=11):
    """通过修改无线配置文件方式修改WiFi信道"""
    tn = None
    try:
        # 连接Telnet
        tn = telnetlib.Telnet(ip)
        
        # 登录
        tn.read_until(b"login")
        tn.write(username.encode('ascii') + b"\n")
        tn.read_until(b"Password")
        tn.write(password.encode('ascii') + b"\n")
        
        # 等待登录成功
        tn.read_until(b"root@XiaoQiang")
        
        # 检查当前信道
        tn.write(b"iw dev wl1 info\n")
        log_message("INFO", f"检查当前信道")
        time.sleep(1)
        response = tn.read_very_eager().decode('ascii')
        
        channel = str(channel)
        # log_message("INFO", f"当前信道信息:{response}")
        if f"channel {channel}" in response:
            log_message("INFO", f"ip:{ip},当前信道已为测试用例正确值:{channel}.")
            return True
        else:
            chl_cmd = f"cp /etc/config/wireless.{channel} /etc/config/wireless"
            tn.write(chl_cmd.encode('ascii') + b"\n")
        
        # 备份无线配置文件
        # tn.write(b"cp /etc/config/wireless /etc/config/wireless.bak\n")
        # time.sleep(1)
        # log_message("INFO", f"备份无线配置文件成功")
        # # 使用sed命令只替换第一次出现的channel配置
        # sed_cmd = f"sed -i '0,/option channel .*/s//option channel {channel}/' /etc/config/wireless\n"
        # log_message("INFO", f"wireless配置文件，正在修改信道:{channel}")
        # tn.write(sed_cmd.encode('ascii'))
        # time.sleep(1)
        
        # 重启无线网络
        tn.write(b"wifi reload\n")
        log_message("INFO", f"重启无线网络，需等待60s")
        timeout = 60
        for i in range(1,61):
            time.sleep(1)
            log_message("INFO",f"等待重启无线网络，剩余:{timeout-i}秒")
        
        # 检查当前信道
        tn.write(b"iw dev wl1 info\n")
        log_message("INFO", f"检查当前信道")
        time.sleep(1)
        response = tn.read_very_eager().decode('ascii')
        
        # log_message("INFO", f"当前信道信息:{response}")
        if f"channel {channel}" in response:
            log_message("INFO", f"ip:{ip},成功修改信道{channel}.")
            return True
    except Exception as e:
        log_message("ERROR", f"ip:{ip},通过配置文件修改信道失败: {e}")
        raise Exception(f"通过配置文件修改信道失败:{e}")
    finally:
        if tn is not None:
            tn.close()

if __name__ == "__main__":
    modify_wifi_channel_via_config(channel=6)