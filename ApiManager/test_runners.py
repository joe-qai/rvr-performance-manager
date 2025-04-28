import re
import time
import random
import logging
from django.http.response import JsonResponse
import pandas as pd
from collections import defaultdict

from ApiManager.utils.log_console import log_message
from .utils.common import extract_bitrate
from .utils.SerialDevice import SerialDevice
from .utils.router_device import modify_wifi_channel_via_config
from .utils.RFMatrix import RFMatrixController
from .utils.Turntable import TurntableController
from .utils.iperf3_server import stop_iperf_server,restart_iperf_server
from .models import PerformanceReport

# 日志收集器
logger = logging.getLogger('ApiManager')

class TestInterrupted(Exception):
    pass

def save_single_angle_report(first_type_cases, writer,device_config,report_id=None):
    """
    保存单角度测试用例到Excel
    """
    dir_group = defaultdict(list)
    rvr_set = set()
    name, angle = None, None

    for case in first_type_cases:
        name = case.get('name')
        angle = case.get('angle')
        direction = case.get('direction')
        rvr_min = case.get('rvr_range_min')
        rvr_max = case.get('rvr_range_max')
        rvr_step = case.get('rvr_step')
        iperf_cmd = case.get('iperf_cmd')
        channel = case.get('channel')
        restart_iperf_server()
        # 1. 初始化RFMatrix和Turntable控制器
        # turntable = TurntableController(device_config['turn_ip'], device_config['turn_port'])
        # rfmatrix = RFMatrixController(device_config['rf_ip'], device_config['rf_port'])
        # 优化：先归零
        # rfmatrix.set_attenuation("SA001 000;SA002 000") or rfmatrix.set_attenuation("SA001 000,SA002 000") or controller.send_command("SA001 000\r\nSA002 000\r\n")
        # rfmatrix.set_attenuation(f"SA001 000")
        # rfmatrix.set_attenuation(f"SA002 000")
        time.sleep(1)
        # 2. 修改WiFi信道
        # if not modify_wifi_channel_via_config(ip=device_config['router_gateway_ip'],channel=channel):
        #     return JsonResponse({"code":9002,"message":"修改信道失败!"})
        
        # 3.初始化串口COM
        # terminal = SerialDevice(port=device_config['com_port'], baudrate=device_config['baud_rate'])
        # 4. 连接所有设备
        # if not all([turntable.connect(), rfmatrix.connect(), terminal.connect()]):
        #     log_message("ERROR","设备连接失败!")
        #     raise Exception("设备连接失败!")
        
        # terminal.login()

        # 5. 开始测试：设置角度
        log_message("INFO",f"设置角度：{angle}度")
        # turntable.set_angle(1,int(angle))
        time.sleep(5) # 等待角度设置完成
        for rvr in range(rvr_min, rvr_max + 1, rvr_step):
            if report_id:
                # 检查是否中断
                report = PerformanceReport.objects.filter(id=report_id).first()
                if report is None:
                    log_message("ERROR", f"未找到id为{report_id}的PerformanceReport，跳过中断检测")
                    break
                if report.interrupted:
                    log_message("INFO",f"测试报告：{report_id}已被中断!")
                    try:
                        time.sleep(1)
                        # terminal.close()
                    except Exception as e:
                        log_message("ERROR",f"关闭串口失败!{e}")
                    try:
                        stop_iperf_server()
                    except Exception as e:
                        log_message("ERROR",f"关闭iperf服务失败!{e}")
                    # 整理收集数据并写入Excel
                    report.status = '4'
                    report.interrupted = True
                    report.save(update_fields=['status','interrupted'])
                    break  # 跳出循环，后续可生成部分报告
            rvr_int = int(rvr/10)
            rvr_set.add(rvr_int)
            # 设置RVR值
            log_message("INFO",f"设置RVR值：{rvr_int}dB")
            # rfmatrix.set_attenuation(f"SA002 {int(rvr):03d}")
            # rfmatrix.set_attenuation(f"SA001 {int(rvr):03d}")
            time.sleep(2)
            # 发送iperf命令
            log_message("INFO",f"发送iperf命令：{iperf_cmd}")
            # terminal.send_command(iperf_cmd+"\r\n")
            # result = terminal.receive_response()
            # bitrate = 0 if result=='error' else extract_bitrate(result,Direction=direction)
            # bitrate = terminal.get_bitrate_with_retry(iperf_cmd,direction)
            bitrate = round(random.uniform(10, 60), 2)
            log_message("INFO",f"角度：{angle},RVR:{rvr_int},iperf方向:{direction},测试带宽：{bitrate}")
            dir_group[direction].append((rvr_int, bitrate))

            if report_id:
                report = PerformanceReport.objects.filter(id=report_id).first()
                if report:
                    total = ((rvr_max - rvr_min) // rvr_step + 1) * len(set([c.get('direction') for c in first_type_cases]))
                    current = sum(len(v) for v in dir_group.values())
                    # 只更新进度，不设置已完成
                    report.progress = int(current / total * 100)
                    if report.interrupted:
                        report.status = '4'
                    report.save(update_fields=['progress', 'status'])
        # 6. 断开所有设备连接
        # terminal.close()
        # rfmatrix.close()
        # turntable.close()
        interrupted_flag = False
        if report_id:
            report = PerformanceReport.objects.filter(id=report_id).first()
            if report and report.interrupted:
                log_message("INFO", f"测试报告：{report_id}已被中止!(外层检测)")
                # 这里直接写入状态，不raise
                report.status = '4'
                report.result = "已中止"
                # 如果有excel路径，写入
                report.file_path = writer.path if hasattr(writer, 'path') else ''
                report.save(update_fields=['status', 'result', 'file_path'])
                # return  # 直接return，后续不再执行
                interrupted_flag = True
    rvr_list = sorted(list(rvr_set))
    
    data = []
    for direction, values in dir_group.items():
        rvr2bit = {r: b for r, b in values}
        row = {'方向': direction}
        for rvr in rvr_list:
            row[f'{rvr}dB'] = rvr2bit.get(rvr, None)
        data.append(row)
    df_first = pd.DataFrame(data)
    raw_sheet_name = f"{name}_单角度_{angle}度"
    sheet_name = re.sub(r'[\[\]\:\*\?\/\\]', '_', raw_sheet_name)[:31]
    df_first.to_excel(writer, sheet_name=sheet_name, index=False)
    worksheet = writer.sheets[sheet_name]
    # 创建Tx图表
    if 'Tx' in dir_group:
        chart_tx = writer.book.add_chart({'type': 'line'})
        chart_tx.add_series({
            'name': 'Tx Bitrate',
            'categories': [sheet_name, 0, 1, 0, len(rvr_list)],
            'values': [sheet_name, 1, 1, 1, len(rvr_list)],
        })
        chart_tx.set_title({'name': 'Tx Bitrate vs RVR'})
        chart_tx.set_x_axis({'name': 'RVR(dB)'})
        chart_tx.set_y_axis({'name': 'Bitrate (Mbps)'})
        worksheet.insert_chart(len(data)+3, 0, chart_tx)
    # 创建Rx图表
    if 'Rx' in dir_group:
        chart_rx = writer.book.add_chart({'type': 'line'})
        chart_rx.add_series({
            'name': 'Rx Bitrate',
            'categories': [sheet_name, 0, 1, 0, len(rvr_list)],
            'values': [sheet_name, 2, 1, 2, len(rvr_list)],
        })
        chart_rx.set_title({'name': 'Rx Bitrate vs RVR'})
        chart_rx.set_x_axis({'name': 'RVR(dB)'})
        chart_rx.set_y_axis({'name': 'Bitrate (Mbps)'})
        worksheet.insert_chart(len(data)+20, 0, chart_rx)
    
    # 检查是否设置了中断标志
    if 'interrupted_flag' in locals() and interrupted_flag:
        return  # 数据写入后再return
    if report_id:
        report = PerformanceReport.objects.filter(id=report_id).first()
        if report and not report.interrupted:
            report.progress = 100
            report.status = '2'
            report.result = "已完成"
            report.file_path = writer.path if hasattr(writer, 'path') else ''
            report.save(update_fields=['progress', 'status', 'result', 'file_path'])

def save_full_angle_report(second_type_cases, writer, device_config):
    """
    保存全角度测试用例到Excel
    """
    case_dict = defaultdict(lambda: {'Tx': None, 'Rx': None})

    for case in second_type_cases:
        case_dict[case.get('name')][case.get('direction')] = case
    
    for name, dirs in case_dict.items():
        tx_case = dirs.get('Tx')
        rx_case = dirs.get('Rx')
        # 初始化rvr_points变量
        rvr_points_tx = []
        rvr_points_rx = []
        
        # 修改这里：将elif改为if，确保Tx和Rx都能处理
        if tx_case:
            angle_min = tx_case.get('angle_min')
            angle_max = tx_case.get('angle_max')
            angle_step = tx_case.get('angle_step')
            rvr_points_tx = tx_case.get('rvr_points_tx', [])

        if rx_case:  # 这里从elif改为if
            angle_min = rx_case.get('angle_min')
            angle_max = rx_case.get('angle_max')
            angle_step = rx_case.get('angle_step')
            rvr_points_rx = rx_case.get('rvr_points_rx', [])
        else:
            continue
        
        # 确保角度范围和步长有效
        if angle_min >= angle_max or angle_step <= 0:
            logger.warning(f"无效的角度范围或步长: min={angle_min}, max={angle_max}, step={angle_step}")
            log_message("ERROR",f"无效的角度范围或步长: min={angle_min}, max={angle_max}, step={angle_step}")
            continue

        # 4. 修改WiFi信道
        channel = tx_case.get('channel') if tx_case else rx_case.get('channel')
        # 1. 初始化RFMatrix和Turntable控制器
        turntable = TurntableController(device_config['turn_ip'], device_config['turn_port'])
        rfmatrix = RFMatrixController(device_config['rf_ip'], device_config['rf_port'])
        # 优化：先归零
        rfmatrix.set_attenuation(f"001 000")
        rfmatrix.set_attenuation(f"002 000")
        time.sleep(60)
        # 2. 修改WiFi信道
        if not modify_wifi_channel_via_config(ip=device_config['router_gateway_ip'],channel=channel):
            return JsonResponse({"code":9002,"message":"修改信道失败!"})
        
        # 3.初始化串口COM
        terminal = SerialDevice(port=device_config['com_port'], baudrate=device_config['baud_rate'])
        # 4. 连接所有设备
        if not all([turntable.connect(), rfmatrix.connect(), terminal.connect()]):
            log_message("ERROR","设备连接失败!")
            raise Exception("设备连接失败!")
        
        terminal.login()
        
        # 5. 开始测试
        tx_data = []
        if tx_case and rvr_points_tx:
            direction = tx_case.get('direction')
            restart_iperf_server()
            for rvr in rvr_points_tx:
                row = [f"{rvr}dB"]
                # 设置RVR值
                log_message("INFO",f"设置RVR值：{rvr}dB")
                rfmatrix.set_attenuation(f"SA000 {int(rvr):03d}")
                time.sleep(2)
                for angle in range(angle_min, angle_max, angle_step):
                    # 设置角度
                    log_message("INFO",f"设置角度：{angle}度")
                    turntable.set_angle(1, angle)
                    time.sleep(5)  # 等待角度设置完成
                    iperf_cmd = tx_case.get('iperf_cmd')
                    # 发送iperf命令
                    log_message("INFO",f"发送iperf命令：{iperf_cmd}")
                    terminal.send_command(iperf_cmd+"\r\n")
                    tx_result = terminal.receive_response() 
                    time.sleep(2)  # 等待结果返回..
                    # 提取bitrate
                    bitrate = 0 if tx_result == 'error' else extract_bitrate(tx_result,Direction=direction)
                    log_message("INFO",f"角度：{angle},RVR:{rvr/10},iperf方向:{direction},测试带宽：{bitrate}")
                    row.append(bitrate)
                    # bitrate = round(random.uniform(30, 40), 2)
                turntable.set_angle(1, 0)
                log_message("INFO",f"测试完一轮全角度，回归零度~")
                time.sleep(5)
                tx_data.append(row)
        rfmatrix.set_attenuation(f"SA001 000")
        rfmatrix.set_attenuation(f"SA002 000")
        time.sleep(60)
        rx_data = []
        if rx_case and rvr_points_rx:
            direction = rx_case.get('direction')
            restart_iperf_server()
            for rvr in rvr_points_rx:
                row = [f"{rvr}dB"]
                # 设置RVR值
                log_message("INFO",f"设置RVR值：{rvr}dB")
                rfmatrix.set_attenuation(f"SA001 {int(rvr):03d}")
                rfmatrix.set_attenuation(f"SA002 {int(rvr):03d}")
                time.sleep(2)
                for angle in range(angle_min, angle_max, angle_step):
                    # 设置角度
                    log_message("INFO",f"设置角度：{angle}度")
                    turntable.set_angle(1, angle)
                    time.sleep(5)  # 等待角度设置完成
                    iperf_cmd = rx_case.get('iperf_cmd')
                    # 发送iperf命令
                    log_message("INFO",f"发送iperf命令：{iperf_cmd}")
                    terminal.send_command(iperf_cmd+"\r\n")
                    rx_result = terminal.receive_response()
                    time.sleep(2)  # 等待结果返回..
                    bitrate = 0 if rx_result == 'error' else extract_bitrate(rx_result,Direction=direction)
                    log_message("INFO",f"角度：{angle},RVR:{rvr/10},iperf方向:{direction},测试带宽：{bitrate}")
                    # bitrate = round(random.uniform(30, 40), 2)
                    row.append(bitrate)
                turntable.set_angle(1, 0)
                log_message("INFO",f"测试完一轮全角度，回归零度~")
                time.sleep(5)
                rx_data.append(row)
        # 6. 断开所有设备连接
        terminal.close()    
        rfmatrix.close()
        turntable.close()
        # 如果没有数据则跳过
        if not tx_data and not rx_data:
            logger.warning(f"没有可用的测试数据: {name}")
            log_message("ERROR",f"没有可用的测试数据: {name}")
            continue

        angle_headers = [f"{a}°" for a in range(angle_min, angle_max, angle_step)]
        sheet_name = re.sub(r'[\[\]\:\*\?\/\\]', '_', f"{name}-全角度")[:31]
        
        try:
            worksheet = writer.book.add_worksheet(sheet_name)
            writer.sheets[sheet_name] = worksheet
            # 写入数据
            if tx_data:
                worksheet.write(0, 0, "角度")
                for col, h in enumerate(angle_headers, 1):
                    worksheet.write(0, col, h)
                for row_idx, row in enumerate(tx_data, 1):
                    for col_idx, val in enumerate(row):
                        worksheet.write(row_idx, col_idx, val)

            if rx_data:
                rx_start_row = len(tx_data) + 2 if tx_data else 0
                worksheet.write(rx_start_row, 0, "Rx角度")  # 添加Rx标识
                for col, h in enumerate(angle_headers, 1):
                    worksheet.write(rx_start_row, col, h)
                for row_idx, row in enumerate(rx_data, rx_start_row + 1):
                    for col_idx, val in enumerate(row):
                        worksheet.write(row_idx, col_idx, val)
                logger.info(f"已写入Rx数据: {len(rx_data)}行")  # 添加日志
                log_message("INFO",f"已写入Rx数据: {len(rx_data)}行")  # 添加日志

            # 创建图表
            total_rows = (len(tx_data) if tx_data else 0) + (len(rx_data) if rx_data else 0)
            
            if tx_data:
                chart_tx = writer.book.add_chart({'type': 'radar'})
                for i in range(len(tx_data)):
                    chart_tx.add_series({
                        'name':       [sheet_name, i + 1, 0],
                        'categories': [sheet_name, 0, 1, 0, len(angle_headers)],
                        'values':     [sheet_name, i + 1, 1, i + 1, len(angle_headers)],
                        'line':       {'width': 1.5}
                    })
                chart_tx.set_title({'name': 'TX Bitrate vs Angle'})
                chart_tx.set_size({'width': 720, 'height': 576})
                worksheet.insert_chart(total_rows + 4, 0, chart_tx)

            if rx_data:
                chart_rx = writer.book.add_chart({'type': 'radar'})
                rx_start_row = len(tx_data) + 2 if tx_data else 0
                for i in range(len(rx_data)):
                    chart_rx.add_series({
                        'name':       [sheet_name, rx_start_row + 1 + i, 0],
                        'categories': [sheet_name, rx_start_row, 1, rx_start_row, len(angle_headers)],
                        'values':     [sheet_name, rx_start_row + 1 + i, 1, rx_start_row + 1 + i, len(angle_headers)],
                        'line':       {'width': 1.5}
                    })
                chart_rx.set_title({'name': 'RX Bitrate vs Angle'})
                chart_rx.set_size({'width': 720, 'height': 576})
                worksheet.insert_chart(total_rows + 24, 0, chart_rx)

        except Exception as e:
            logger.error(f"生成报告时出错: {str(e)}")
            log_message("ERROR",f"生成报告时出错: {str(e)}")
            continue


def save_mixed_angle_report(third_type_cases, writer,device_config):
    """
    保存选择的测试用例到Excel
    """
    case_group = defaultdict(list)
    # 获取路由网关ip
    for case in third_type_cases:
        if case.get('type') == 'single_angle':
            key = f"{case.get('name', '用例')}|single|{case.get('angle', 0)}"
        elif case.get('type') == 'full_angle':
            key = f"{case.get('name', '用例')}|full|{case.get('angle_min', 0)}|{case.get('angle_max', 0)}|{case.get('angle_step', 1)}"
        else:
            key = case.get('name', '用例')
        case_group[key].append(case)

    # 4. 遍历用例组
    for _, case_list in case_group.items():
        case_type = case_list[0].get('type')
        if case_type == 'single_angle':
            base_case = case_list[0]
            rvr_min = int(base_case.get('rvr_range_min', 0))
            rvr_max = int(base_case.get('rvr_range_max', 0))
            rvr_step = int(base_case.get('rvr_step', 1))
            angle = base_case.get('angle', 0)
            channel = base_case.get('channel', 1)
            # 1. 初始化RFMatrix和Turntable控制器
            turntable = TurntableController(device_config['turn_ip'], device_config['turn_port'])
            rfmatrix = RFMatrixController(device_config['rf_ip'], device_config['rf_port'])
            # 优化：先归零
            rfmatrix.set_attenuation(f"SA001 000")
            rfmatrix.set_attenuation(f"SA002 000")
            time.sleep(60)
            # 2. 修改WiFi信道
            if not modify_wifi_channel_via_config(ip=device_config['router_gateway_ip'],channel=channel):
                return JsonResponse({"code":9002,"message":"修改信道失败!"})
            
            # 3.初始化串口COM
            terminal = SerialDevice(port=device_config['com_port'], baudrate=device_config['baud_rate'])
            # 4. 连接所有设备
            if not all([turntable.connect(), rfmatrix.connect(), terminal.connect()]):
                log_message("ERROR","设备连接失败!")
                raise Exception("设备连接失败!")
            terminal.login()
            rvr_list = [int(rvr/10) for rvr in range(rvr_min, rvr_max + 1, rvr_step)]
            data = []
            header = ['方向'] + [f'{rvr}dB' for rvr in rvr_list]
            data.append(header)
            tx_row = None
            rx_row = None
            
            if turntable:
                # 设置角度
                turntable.set_angle(1, angle)
                log_message("INFO",f"设置单角度：{angle}")
                time.sleep(5) # 等待角度设置完成

            for case in case_list:
                direction = case.get('direction', '')
                try:
                    if direction.upper() == 'TX':
                        restart_iperf_server()
                        terminal.login()
                        row = ['Tx']
                        for rvr in range(rvr_min, rvr_max + 1, rvr_step):
                            # 设置RVR值
                            log_message("INFO",f"设置RVR衰减值：{rvr}")
                            rfmatrix.set_attenuation(f"SA001 {int(rvr):03d}")
                            rfmatrix.set_attenuation(f"SA002 {int(rvr):03d}")   
                            time.sleep(2) 
                            # 发送iperf命令
                            iperf_cmd = case.get('iperf_cmd', '')
                            log_message("INFO",f"发送iperf命令：{iperf_cmd}")
                            # terminal.send_command(iperf_cmd+"\r\n")
                            # 接收结果
                            # tx_result = terminal.receive_response()
                            # time.sleep(2) 
                            # 提取bitrate
                            # bitrate = 0 if tx_result == 'error' else extract_bitrate(tx_result,Direction=direction)
                            bitrate = terminal.get_bitrate_with_retry(iperf_cmd,direction,max_retries=3, retry_interval=1)
                            log_message("INFO",f"角度：{angle},RVR:{rvr/10},iperf方向:{direction},测试带宽：{bitrate}")
                            row.append(bitrate)
                            # bitrate = round(random.uniform(10, 60), 2)
                        tx_row = row
                        stop_iperf_server()
                        rfmatrix.set_attenuation(f"SA001 000")
                        rfmatrix.set_attenuation(f"SA002 000")
                        time.sleep(60)
                    if direction.upper() == 'RX':
                        row = ['Rx']
                        restart_iperf_server()
                        terminal.login()
                        for rvr in range(rvr_min, rvr_max + 1, rvr_step):
                            # 设置RVR
                            log_message("INFO",f"设置RVR衰减值：{rvr}")
                            rfmatrix.set_attenuation(f"SA001 {int(rvr):03d}")
                            rfmatrix.set_attenuation(f"SA002 {int(rvr):03d}")
                            time.sleep(2) 
                            iperf_cmd = case.get('iperf_cmd', '')
                            log_message("INFO",f"发送{direction}方向iperf命令：{iperf_cmd}")
                            bitrate = terminal.get_bitrate_with_retry(iperf_cmd,direction,max_retries=3, retry_interval=1)
                            # terminal.send_command(iperf_cmd+"\r\n")
                            # result = terminal.receive_response()
                            # time.sleep(2) 
                            # bitrate = 0 if result == 'error' else extract_bitrate(result,Direction=direction)
                            log_message("INFO",f"角度：{angle},RVR:{rvr/10},iperf方向:{direction},测试带宽：{bitrate}")
                            row.append(bitrate)
                            # bitrate = round(random.uniform(10, 60), 2)
                        rx_row = row
                        stop_iperf_server()
                except Exception as e:
                    raise Exception(f"测试进程中断:{e} ~")

            if tx_row:
                data.append(tx_row)
            if rx_row:
                data.append(rx_row)
            raw_sheet_name = f"{base_case.get('name', '用例')}_单角度_{angle}度"
            sheet_name = re.sub(r'[\[\]\:\*\?\/\\]', '_', raw_sheet_name)[:31]
            worksheet = writer.book.add_worksheet(sheet_name)
            writer.sheets[sheet_name] = worksheet
            for row_idx, row in enumerate(data):
                for col_idx, val in enumerate(row):
                    worksheet.write(row_idx, col_idx, val)
            chart_row_offset = len(data) + 2
            if tx_row:
                chart = writer.book.add_chart({'type': 'line'})
                chart.add_series({
                    'name': "Tx",
                    'categories': [sheet_name, 0, 1, 0, len(rvr_list)],
                    'values': [sheet_name, 1, 1, 1, len(rvr_list)],
                })
                chart.set_title({'name': "Tx Bitrate vs RVR"})
                chart.set_x_axis({'name': 'RVR(dB)'})
                chart.set_y_axis({'name': 'Bitrate (Mbps)'})
                worksheet.insert_chart(chart_row_offset, 0, chart)
                chart_row_offset += 16
            if rx_row:
                chart = writer.book.add_chart({'type': 'line'})
                chart.add_series({
                    'name': "Rx",
                    'categories': [sheet_name, 0, 1, 0, len(rvr_list)],
                    'values': [sheet_name, 2 if tx_row else 1, 1, 2 if tx_row else 1, len(rvr_list)],
                })
                chart.set_title({'name': "Rx Bitrate vs RVR"})
                chart.set_x_axis({'name': 'RVR(dB)'})
                chart.set_y_axis({'name': 'Bitrate (Mbps)'})
                worksheet.insert_chart(chart_row_offset, 0, chart)
                chart_row_offset += 16

        elif case_type == 'full_angle':
            base_case = case_list[0]
            angle_min = int(base_case.get('angle_min', 0))
            angle_max = int(base_case.get('angle_max', 0))
            angle_step = int(base_case.get('angle_step', 1))
            angle_headers = [f"{a}°" for a in range(angle_min, angle_max, angle_step)]
            tx_rows = []
            rx_rows = []
            # 修改WiFi信道
            channel = base_case.get('channel', 1)
            
            # 1. 初始化RFMatrix和Turntable控制器
            turntable = TurntableController(device_config['turn_ip'], device_config['turn_port'])
            rfmatrix = RFMatrixController(device_config['rf_ip'], device_config['rf_port'])
            # 优化：先归零
            rfmatrix.set_attenuation(f"SA001 000")
            rfmatrix.set_attenuation(f"SA002 000")
            time.sleep(60)
            # 2. 修改WiFi信道
            if not modify_wifi_channel_via_config(ip=device_config['router_gateway_ip'],channel=channel):
                return JsonResponse({"code":9002,"message":"修改信道失败!"})
            
            # 3.初始化串口COM
            terminal = SerialDevice(port=device_config['com_port'], baudrate=device_config['baud_rate'])
            # 4. 连接所有设备
            if not all([turntable.connect(), rfmatrix.connect(), terminal.connect()]):
                log_message("ERROR","设备连接失败!")
                raise Exception("设备连接失败!")
            
            terminal.login()

            for case in case_list:
                direction = case.get('direction')
                terminal = SerialDevice(port=device_config['com_port'], baudrate=device_config['baud_rate'])
                terminal.connect()
                terminal.login()

                try:
                    if direction.upper() == 'TX' and case.get('rvr_points_tx'):
                        restart_iperf_server()
                        terminal.login()
                        for rvr in case.get('rvr_points_tx', []):
                            row = [f"Tx-{rvr}dB"]
                            # 设置RVR值
                            log_message("INFO",f"设置RVR衰减值:{int(rvr)/10}")
                            rfmatrix.set_attenuation(f"SA001 {int(rvr):03d}")
                            rfmatrix.set_attenuation(f"SA002 {int(rvr):03d}")
                            time.sleep(2) 
                            for angle in range(angle_min, angle_max, angle_step):
                                # 设置角度
                                log_message("INFO",f"设置转台至角度:{angle}")
                                turntable.set_angle(1, angle)
                                time.sleep(5)  # 等待角度设置完成
                                # 发送iperf命令
                                iperf_cmd = case.get('iperf_cmd')
                                log_message("INFO",f"发送iperf命令：{iperf_cmd}")
                                # terminal.send_command(iperf_cmd+"\r\n")
                                # 接收结果
                                # result = terminal.receive_response()
                                # time.sleep(2) 
                                # 提取bitrate
                                # bitrate = 0 if result == 'error' else extract_bitrate(result,Direction=direction)
                                bitrate = terminal.get_bitrate_with_retry(iperf_cmd,direction,max_retries=3, retry_interval=1)
                                log_message("INFO",f"角度：{angle},RVR:{rvr},iperf方向:{direction},测试带宽：{bitrate}")
                                # bitrate = round(random.uniform(30, 40), 2)
                                row.append(bitrate)
                            turntable.set_angle(1, 0)
                            log_message("INFO",f"测试完一轮全角度，回归零度~")
                            time.sleep(5)
                            tx_rows.append(row)
                        rfmatrix.set_attenuation(f"SA001 000")
                        rfmatrix.set_attenuation(f"SA002 000")
                        time.sleep(60)
                        stop_iperf_server()
                    if direction.upper() == 'RX' and case.get('rvr_points_rx'):
                        restart_iperf_server()
                        terminal.login()
                        for rvr in case.get('rvr_points_rx', []):
                            row = [f"Rx-{rvr}dB"]
                            # 设置RVR值
                            rfmatrix.set_attenuation(f"SA001 {int(rvr):03d}")
                            rfmatrix.set_attenuation(f"SA002 {int(rvr):03d}")
                            time.sleep(2) 
                            for angle in range(angle_min, angle_max, angle_step):
                                # 设置角度
                                log_message("INFO",f"设置转台至角度:{angle}")
                                turntable.set_angle(1, angle)
                                time.sleep(5)  # 等待角度设置完成
                                # 发送iperf命令
                                iperf_cmd = case.get('iperf_cmd')
                                log_message("INFO",f"发送iperf命令：{iperf_cmd}")
                                bitrate = terminal.get_bitrate_with_retry(iperf_cmd,direction,max_retries=3, retry_interval=1)
                                # terminal.send_command(iperf_cmd+"\r\n")
                                # 接收结果
                                # result = terminal.receive_response()
                                # time.sleep(2) 
                                # bitrate = 0 if result == 'error' else extract_bitrate(result,Direction=direction)
                                log_message("INFO",f"角度：{angle},RVR:{rvr},iperf方向:{direction},测试带宽：{bitrate}")
                                # bitrate = round(random.uniform(30, 40), 2)
                                row.append(bitrate)
                            turntable.set_angle(1, 0)
                            log_message("INFO",f"测试完一轮全角度，回归零度~")
                            time.sleep(5)
                            rx_rows.append(row)
                        stop_iperf_server()
                except Exception as e:
                    log_message("ERROR",f"测试进程中断:{e} ~")
                    raise Exception(f"测试进程中断:{e} ~")

            # 5. 断开所有设备连接
            terminal.close()
            turntable.close()
            rfmatrix.close()

            if not tx_rows and not rx_rows:
                continue
            raw_sheet_name = f"{base_case.get('name', '用例')}_全角度"
            sheet_name = re.sub(r'[\[\]\:\*\?\/\\]', '_', raw_sheet_name)[:31]
            worksheet = writer.book.add_worksheet(sheet_name)
            writer.sheets[sheet_name] = worksheet
            worksheet.write(0, 0, "RVR(dB)/角度")
            for col, h in enumerate(angle_headers, 1):
                worksheet.write(0, col, h)
            row_idx = 1
            for row in tx_rows:
                for col_idx, val in enumerate(row):
                    worksheet.write(row_idx, col_idx, val)
                row_idx += 1
            for row in rx_rows:
                for col_idx, val in enumerate(row):
                    worksheet.write(row_idx, col_idx, val)
                row_idx += 1
            chart_row_offset = row_idx + 2
            if tx_rows:
                chart_tx = writer.book.add_chart({'type': 'radar'})
                for i in range(len(tx_rows)):
                    chart_tx.add_series({
                        'name': tx_rows[i][0],
                        'categories': [sheet_name, 0, 1, 0, len(angle_headers)],
                        'values': [sheet_name, 1 + i, 1, 1 + i, len(angle_headers)],
                    })
                chart_tx.set_title({'name': 'Tx Bitrate vs Angle'})
                chart_tx.set_x_axis({'name': 'Angle'})
                chart_tx.set_y_axis({'name': 'Bitrate (Mbps)'})
                worksheet.insert_chart(chart_row_offset, 0, chart_tx)
                chart_row_offset += 18
            if rx_rows:
                chart_rx = writer.book.add_chart({'type': 'radar'})
                for i in range(len(rx_rows)):
                    chart_rx.add_series({
                        'name': rx_rows[i][0],
                        'categories': [sheet_name, 0, 1, 0, len(angle_headers)],
                        'values': [sheet_name, 1 + len(tx_rows) + i, 1, 1 + len(tx_rows) + i, len(angle_headers)],
                    })
                chart_rx.set_title({'name': 'Rx Bitrate vs Angle'})
                chart_rx.set_x_axis({'name': 'Angle'})
                chart_rx.set_y_axis({'name': 'Bitrate (Mbps)'})
                worksheet.insert_chart(chart_row_offset, 0, chart_rx)
                chart_row_offset += 18