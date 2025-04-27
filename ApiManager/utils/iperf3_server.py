import subprocess
import platform
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

from .log_console import log_message

def is_iperf_running():
    """检测是否有 iperf 进程正在运行"""
    system = platform.system()
    if system == "Linux":
        try:
            result = subprocess.run(["pgrep", "-f", "iperf"], capture_output=True, text=True)
            return result.returncode == 0
        except FileNotFoundError:
            return False
    elif system == "Windows":
        try:
            result = subprocess.run(["tasklist", "|", "findstr", "iperf3"], capture_output=True, text=True, shell=True)
            return result.returncode == 0
        except FileNotFoundError:
            return False
    else:
        log_message("WARNING",f"不支持的操作系统: {system}")
        return False

def is_port_listening(port=5201):
    """检测端口 5201 是否被监听"""
    system = platform.system()
    if system == "Linux":
        try:
            result = subprocess.run(["ss", "-tuln", "|", "grep", f":{port}"], capture_output=True, text=True, shell=True)
            return result.returncode == 0
        except FileNotFoundError:
            try:
                result = subprocess.run(["netstat", "-tuln", "|", "grep", f":{port}"], capture_output=True, text=True, shell=True)
                return result.returncode == 0
            except FileNotFoundError:
                return False
    elif system == "Windows":
        try:
            result = subprocess.run(["netstat", "-ano", "|", "findstr", f":{port}"], capture_output=True, text=True, shell=True)
            return result.returncode == 0
        except FileNotFoundError:
            return False
    else:
        print(f"不支持的操作系统: {system}")
        return False

def start_iperf_server():
    """启动 iperf 服务"""
    system = platform.system()
    log_file = os.path.join(BASE_DIR.parent,'logs',"iperf_server.log")  # 你可以根据需要修改日志文件路径
    if system == "Linux":
        try:
            with open(log_file, "a") as f:
                subprocess.Popen(
                    ["nohup", "iperf", "-s", "-p", "5201", "&"],
                    stdout=f,
                    stderr=f
                )
            log_message("INFO", f"iperf 服务已启动（后台运行），日志输出到 {log_file}")
        except Exception as e:
            log_message("WARNING", f"启动 iperf 服务失败: {e}")
    elif system == "Windows":
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
            # 构建 iperf 命令，如果环境没有配置iperf则启动工程结构下的iperf服务
            iperf_path = os.path.join(BASE_DIR.parent, 'iperf3_Server', 'iperf3.exe')
            with open(log_file, "a") as f:
                try:
                    subprocess.Popen(
                        ["iperf3", "-s", "-p", "5201"],
                        stdout=f,
                        stderr=f,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                        startupinfo=startupinfo
                    )
                except:
                    subprocess.Popen(
                        [iperf_path, "-s", "-p", "5201"],
                        stdout=f,
                        stderr=f,
                        creationflags=subprocess.CREATE_NO_WINDOW,
                        startupinfo=startupinfo
                    )
            log_message("INFO", f"iperf 服务已启动（后台运行），日志输出到 {log_file}")
        except Exception as e:
            log_message("ERROR", f"启动 iperf 服务失败: {e}")
    else:
        log_message("ERROR", f"启动 iperf 服务失败: {system}")

def stop_iperf_server():
    """停止 iperf 服务"""
    system = platform.system()
    if system == "Linux":
        try:
            result = subprocess.run(["pkill", "-f", "iperf"], capture_output=True, text=True)
            if result.returncode == 0:
                log_message("INFO","iperf 服务已停止")
            else:
                log_message("WARNING","未找到正在运行的 iperf 服务")
        except FileNotFoundError:
             log_message("ERROR","pkill 命令未找到")
    elif system == "Windows":
        try:
            result = subprocess.run(["taskkill", "/F", "/IM", "iperf3.exe"], capture_output=True, text=True, shell=True)
            if result.returncode == 0:
                 log_message("INFO","iperf 服务已停止")
            else:
                log_message("WARNING","未找到正在运行的 iperf 服务")
        except FileNotFoundError:
            log_message("ERROR","taskkill 命令未找到")
    else:
        log_message("WARNING",f"不支持的操作系统: {system}")


if __name__ == "__main__":
    print(BASE_DIR)