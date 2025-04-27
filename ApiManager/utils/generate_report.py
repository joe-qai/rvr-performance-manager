import pandas as pd
import base64
from io import BytesIO
import matplotlib.pyplot as plt
import numpy as np
import openpyxl
from openpyxl import load_workbook, Workbook
from openpyxl.chart import RadarChart, Reference
from openpyxl.utils.dataframe import dataframe_to_rows
import os

from ApiManager.utils.log_console import log_message

def generate_excel_with_radar_charts(df, excel_path):
    """
    生成Excel文件并插入雷达图，以角度为圆周，不同衰减值为数据系列
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "测试结果"

    # 获取所有角度和衰减值
    angles = sorted(df['Angle'].unique())
    rvrs = sorted(df['RVR(dB)'].unique())

    # 写入TX数据部分
    # TX表头
    tx_headers = ['角度'] + [f"{angle}°" for angle in angles]
    ws.append(tx_headers)
    
    # 写入TX数据
    for rvr in rvrs:
        tx_data = []
        for angle in angles:
            tx_value = df[(df['RVR(dB)'] == rvr) & (df['Angle'] == angle) & (df['TX Bitrate'].notnull())]['TX Bitrate'].values
            tx_data.append(tx_value[0] if len(tx_value) > 0 else None)
        tx_row = [f"{rvr}dB TX"] + tx_data
        ws.append(tx_row)
    
    # 空行分隔
    ws.append([])
    
    # 写入RX数据部分
    # RX表头
    rx_headers = ['角度'] + [f"{angle}°" for angle in angles]
    ws.append(rx_headers)
    
    # 写入RX数据
    for rvr in rvrs:
        rx_data = []
        for angle in angles:
            rx_value = df[(df['RVR(dB)'] == rvr) & (df['Angle'] == angle) & (df['RX Bitrate'].notnull())]['RX Bitrate'].values
            rx_data.append(rx_value[0] if len(rx_value) > 0 else None)
        rx_row = [f"{rvr}dB RX"] + rx_data
        ws.append(rx_row)

    # 创建TX雷达图
    tx_chart = RadarChart()
    tx_chart.title = "TX Bitrate vs Angle"
    tx_chart.style = 2
    tx_chart.type = "filled"  # 使用填充样式

    # 添加TX数据到雷达图
    tx_data = Reference(ws, min_col=2, min_row=2, max_col=len(tx_headers), max_row=len(rvrs) + 1)
    tx_categories = Reference(ws, min_col=2, min_row=1, max_col=len(tx_headers), max_row=1)
    tx_chart.add_data(tx_data, titles_from_data=True, from_rows=True)
    tx_chart.set_categories(tx_categories)

    # 设置TX图例 - 使用SeriesLabel
    for i in range(len(rvrs)):
        if hasattr(tx_chart.series[i], 'graphicalProperties'):
            tx_chart.series[i].graphicalProperties.line.solidFill = "4472C4"  # 蓝色系列
            tx_chart.series[i].graphicalProperties.line.width = 20000  # 线宽
        # 使用SeriesLabel设置系列标题
        tx_chart.series[i].tx = openpyxl.chart.series.SeriesLabel()
        tx_chart.series[i].tx.v = ws.cell(row=i+2, column=1).value

    # 插入TX雷达图到工作表
    ws.add_chart(tx_chart, "F5")

    # 创建RX雷达图
    rx_chart = RadarChart()
    rx_chart.title = "RX Bitrate vs Angle"
    rx_chart.style = 2
    rx_chart.type = "filled"  # 使用填充样式

    # 添加RX数据到雷达图
    rx_start_row = len(rvrs) + 3
    rx_data = Reference(ws, min_col=2, min_row=rx_start_row+1, max_col=len(rx_headers), max_row=rx_start_row + len(rvrs))
    rx_categories = Reference(ws, min_col=2, min_row=rx_start_row, max_col=len(rx_headers), max_row=rx_start_row)
    rx_chart.add_data(rx_data, titles_from_data=True, from_rows=True)
    rx_chart.set_categories(rx_categories)

    # 设置RX图例 - 使用SeriesLabel
    for i in range(len(rvrs)):
        if hasattr(rx_chart.series[i], 'graphicalProperties'):
            rx_chart.series[i].graphicalProperties.line.solidFill = "ED7D31"  # 橙色系列
            rx_chart.series[i].graphicalProperties.line.width = 20000  # 线宽
        # 使用SeriesLabel设置系列标题
        rx_chart.series[i].tx = openpyxl.chart.series.SeriesLabel()
        rx_chart.series[i].tx.v = ws.cell(row=rx_start_row+i+1, column=1).value

    # 插入RX雷达图到工作表
    ws.add_chart(rx_chart, "F20")

    # 保存Excel文件
    wb.save(excel_path)



def excel_to_html_report(excel_path, html_path):
    """
    将Excel测试结果转换为HTML报告
    """
    # 读取CSV原始数据，确保数据完整性
    csv_path = 'test_results.csv'
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
    else:
        # 如果CSV不存在，尝试从Excel读取
        df = pd.read_excel(excel_path, sheet_name='测试结果')
    
    # 获取所有角度和衰减值
    angles = sorted(df['Angle'].unique())
    rvrs = sorted(df['RVR(dB)'].unique())
    
    # 创建HTML文件
    with open(html_path, 'w', encoding='utf-8') as f:
        # HTML头部和样式
        f.write('''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>无线性能测试报告</title>
    <style>
        body {
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .report-header {
            text-align: center;
            margin-bottom: 30px;
            background-color: #fff;
            padding: 20px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
        }
        h1 {
            color: #2c3e50;
            margin-bottom: 10px;
        }
        .report-section {
            background-color: #fff;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.1);
        }
        h2 {
            color: #3498db;
            border-bottom: 1px solid #eee;
            padding-bottom: 10px;
            margin-top: 0;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }
        th, td {
            padding: 12px 15px;
            text-align: center;
            border: 1px solid #ddd;
        }
        th {
            background-color: #f2f2f2;
            font-weight: bold;
        }
        tr:nth-child(even) {
            background-color: #f9f9f9;
        }
        .chart-container {
            display: flex;
            justify-content: center;
            margin: 20px 0;
        }
        .chart {
            max-width: 100%;
            height: auto;
        }
        .summary {
            background-color: #e8f4f8;
            padding: 15px;
            border-radius: 5px;
            margin-top: 20px;
        }
        .footer {
            text-align: center;
            margin-top: 30px;
            font-size: 14px;
            color: #7f8c8d;
        }
    </style>
</head>
<body>
    <div class="report-header">
        <h1>无线性能测试报告</h1>
        <p>测试日期: ''' + pd.Timestamp.now().strftime('%Y-%m-%d') + '''</p>
    </div>
''')

        # 测试概述部分
        f.write('''
    <div class="report-section">
        <h2>测试概述</h2>
        <div class="summary">
            <p>本测试报告展示了不同角度和衰减值下的无线性能测试结果。</p>
            <p>测试角度范围: 0° - 360°，步进: 30°</p>
            <p>测试衰减值: ''' + ', '.join([f"{rvr}dB" for rvr in rvrs]) + '''</p>
            <p>测试内容包括TX(发送)和RX(接收)性能测试。</p>
        </div>
    </div>
''')

        # 生成TX数据表格
        f.write('''
    <div class="report-section">
        <h2>TX性能测试数据</h2>
        <table>
            <tr>
                <th>角度/衰减</th>
''')
        # 表头 - 角度
        for angle in angles:
            f.write(f'<th>{angle}°</th>\n')
        f.write('</tr>\n')
        
        # 表格数据 - TX
        for rvr in rvrs:
            f.write(f'<tr>\n<td>{rvr}dB</td>\n')
            for angle in angles:
                tx_value = df[(df['RVR(dB)'] == rvr) & (df['Angle'] == angle) & df['TX Bitrate'].notnull()]['TX Bitrate'].values
                tx_str = f"{tx_value[0]}" if len(tx_value) > 0 else "-"
                f.write(f'<td>{tx_str}</td>\n')
            f.write('</tr>\n')
        f.write('</table>\n')
        
        # 生成TX雷达图
        f.write('<div class="chart-container">\n')
        fig = plt.figure(figsize=(10, 8))
        ax = fig.add_subplot(111, polar=True)
        
        # 转换角度为弧度
        theta = np.array([angle * np.pi/180 for angle in angles])
        # 确保闭合
        theta = np.append(theta, theta[0])
        
        for rvr in rvrs:
            values = []
            for angle in angles:
                tx_value = df[(df['RVR(dB)'] == rvr) & (df['Angle'] == angle) & df['TX Bitrate'].notnull()]['TX Bitrate'].values
                values.append(float(tx_value[0]) if len(tx_value) > 0 else 0)
            # 确保闭合
            values = np.append(values, values[0])
            ax.plot(theta, values, label=f'{rvr}dB', linewidth=2, marker='o')
        
        ax.set_title('TX Bitrate vs Angle', size=15)
        ax.set_xticks(theta[:-1])
        ax.set_xticklabels([f'{angle}°' for angle in angles])
        ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.0))
        
        buf = BytesIO()
        plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        f.write(f'<img src="data:image/png;base64,{img_base64}" class="chart" alt="TX Bitrate Radar Chart">\n')
        plt.close(fig)
        f.write('</div>\n</div>\n')
        
        # 生成RX数据表格
        f.write('''
    <div class="report-section">
        <h2>RX性能测试数据</h2>
        <table>
            <tr>
                <th>角度/衰减</th>
''')
        # 表头 - 角度
        for angle in angles:
            f.write(f'<th>{angle}°</th>\n')
        f.write('</tr>\n')
        
        # 表格数据 - RX
        for rvr in rvrs:
            f.write(f'<tr>\n<td>{rvr}dB</td>\n')
            for angle in angles:
                rx_value = df[(df['RVR(dB)'] == rvr) & (df['Angle'] == angle) & df['RX Bitrate'].notnull()]['RX Bitrate'].values
                rx_str = f"{rx_value[0]}" if len(rx_value) > 0 else "-"
                f.write(f'<td>{rx_str}</td>\n')
            f.write('</tr>\n')
        f.write('</table>\n')
        
        # 生成RX雷达图
        f.write('<div class="chart-container">\n')
        fig = plt.figure(figsize=(10, 8))
        ax = fig.add_subplot(111, polar=True)
        
        for rvr in rvrs:
            values = []
            for angle in angles:
                rx_value = df[(df['RVR(dB)'] == rvr) & (df['Angle'] == angle) & df['RX Bitrate'].notnull()]['RX Bitrate'].values
                values.append(float(rx_value[0]) if len(rx_value) > 0 else 0)
            # 确保闭合
            values = np.append(values, values[0])
            ax.plot(theta, values, label=f'{rvr}dB', linewidth=2, marker='o')
        
        ax.set_title('RX Bitrate vs Angle', size=15)
        ax.set_xticks(theta[:-1])
        ax.set_xticklabels([f'{angle}°' for angle in angles])
        ax.legend(loc='upper right', bbox_to_anchor=(1.3, 1.0))
        
        buf = BytesIO()
        plt.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        f.write(f'<img src="data:image/png;base64,{img_base64}" class="chart" alt="RX Bitrate Radar Chart">\n')
        plt.close(fig)
        f.write('</div>\n</div>\n')
        
        # 结论部分
        f.write('''
    <div class="report-section">
        <h2>测试结论</h2>
        <div class="summary">
            <p>根据测试数据分析，可以得出以下结论：</p>
            <ul>
                <li>TX性能在不同角度和衰减值下表现各异，详见TX性能测试数据和雷达图。</li>
                <li>RX性能在不同角度和衰减值下表现各异，详见RX性能测试数据和雷达图。</li>
                <li>建议在实际应用中，根据测试结果选择最佳的角度和衰减值组合。</li>
            </ul>
        </div>
    </div>
    
    <div class="footer">
        <p>本报告由自动测试系统生成 &copy; ''' + pd.Timestamp.now().strftime('%Y') + '''</p>
    </div>
</body>
</html>
''')

    with open(html_path, 'r', encoding='utf-8') as f:
        html_content = f.read()
    log_message("INFO",f"html源码内容：{html_content}")

    return html_path


def generate_excel_with_dynamic_charts(df, excel_path):
    """
    生成Excel文件并插入动态图表
    """
    wb = Workbook()
    ws = wb.active  # 获取现有的第一个工作表
    ws.title = "T3PU目标门锁"  # 更改工作表名称

    # 写入表头
    headers = ['衰减功率'] + [f"{atten}dB" for atten in df['RVR(dB)'].unique()]
    ws.append(headers)

    # 写入TX数据
    tx_row = ['TX'] + df[df['TX Bitrate'].notnull()]['TX Bitrate'].tolist()
    ws.append(tx_row)

    # 写入RX数据
    rx_row = ['RX'] + df[df['RX Bitrate'].notnull()]['RX Bitrate'].tolist()
    ws.append(rx_row)

    # 创建Tx图表
    tx_chart = LineChart()
    tx_chart.title = "RVR vs TX Bitrate"
    tx_chart.x_axis.title = "RVR (dB)"
    tx_chart.y_axis.title = "TX Bitrate (Mbits/sec)"

    # 添加Tx数据到图表
    tx_data = Reference(ws, min_col=2, min_row=2, max_col=len(headers), max_row=2)
    tx_categories = Reference(ws, min_col=2, min_row=1, max_col=len(headers))
    tx_chart.add_data(tx_data, titles_from_data=False)
    tx_chart.set_categories(tx_categories)

    # 插入Tx图表到工作表
    ws.add_chart(tx_chart, "B5")

    # 创建Rx图表
    rx_chart = LineChart()
    rx_chart.title = "RVR vs RX Bitrate"
    rx_chart.x_axis.title = "RVR (dB)"
    rx_chart.y_axis.title = "RX Bitrate (Mbits/sec)"

    # 添加Rx数据到图表
    rx_data = Reference(ws, min_col=2, min_row=3, max_col=len(headers), max_row=3)
    rx_categories = Reference(ws, min_col=2, min_row=1, max_col=len(headers))
    rx_chart.add_data(rx_data, titles_from_data=False)
    rx_chart.set_categories(rx_categories)

    # 插入Rx图表到工作表
    ws.add_chart(rx_chart, "B20")

    # 保存Excel文件
    wb.save(excel_path)


def excel_to_html(excel_path, html_path):
    # 读取Excel数据
    df = pd.read_excel(excel_path, sheet_name='T3PU目标门锁')
    
    # 创建HTML文件
    with open(html_path, 'w') as f:
        f.write('<html><head><title>测试报告</title><style>')
        f.write('body { font-family: Arial, sans-serif; margin: 20px; }')
        f.write('table { border-collapse: collapse; width: 100%; margin-bottom: 20px; }')
        f.write('th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }')
        f.write('th { background-color: #f2f2f2; }')
        f.write('h1, h2 { color: #333; }')
        f.write('</style></head><body>')
        f.write('<h1>测试报告</h1>')

        # 写入表格数据
        f.write('<h2>数据表格</h2>')
        f.write(df.to_html(index=False, classes='dataframe'))

        # 直接从CSV文件读取原始数据
        csv_df = pd.read_csv('test_results.csv')
        
        # TX图表
        if 'TX Bitrate' in csv_df.columns:
            tx_data = csv_df[csv_df['TX Bitrate'].notnull()]
            if not tx_data.empty:
                fig, ax = plt.subplots(figsize=(10, 6))
                ax.plot(tx_data['RVR(dB)'], tx_data['TX Bitrate'], marker='o', label='TX')
                ax.set_title("RVR vs TX Bitrate")
                ax.set_xlabel("RVR (dB)")
                ax.set_ylabel("TX Bitrate (Mbits/sec)")
                ax.grid(True)
                ax.legend()
                
                buf = BytesIO()
                plt.savefig(buf, format='png', dpi=100)
                buf.seek(0)
                img_base64 = base64.b64encode(buf.read()).decode('utf-8')
                f.write('<h2>RVR vs TX Bitrate</h2>')
                f.write(f'<img src="data:image/png;base64,{img_base64}" style="max-width:100%;" />')
                plt.close(fig)
        
        # RX图表
        if 'RX Bitrate' in csv_df.columns:
            rx_data = csv_df[csv_df['RX Bitrate'].notnull()]
            if not rx_data.empty:
                fig, ax = plt.subplots(figsize=(10, 6))
                ax.plot(rx_data['RVR(dB)'], rx_data['RX Bitrate'], marker='x', label='RX')
                ax.set_title("RVR vs RX Bitrate")
                ax.set_xlabel("RVR (dB)")
                ax.set_ylabel("RX Bitrate (Mbits/sec)")
                ax.grid(True)
                ax.legend()
                
                buf = BytesIO()
                plt.savefig(buf, format='png', dpi=100)
                buf.seek(0)
                img_base64 = base64.b64encode(buf.read()).decode('utf-8')
                f.write('<h2>RVR vs RX Bitrate</h2>')
                f.write(f'<img src="data:image/png;base64,{img_base64}" style="max-width:100%;" />')
                plt.close(fig)

        f.write('</body></html>')



def generate_report_file(first_type_results, second_type_results, third_type_results_dict, filename):
    # first_type_results: {'Tx': [...], 'Rx': [...]}
    # second_type_results: {'Tx': [...], 'Rx': [...]}
    # third_type_results_dict: {case_name: [...], ...}
    with pd.ExcelWriter(filename) as writer:
        # 第一类
        if first_type_results:
            df_first = pd.DataFrame(first_type_results)
            df_first.to_excel(writer, sheet_name='单角度性能', index=False)
        # 第二类
        if second_type_results:
            df_second = pd.DataFrame(second_type_results)
            df_second.to_excel(writer, sheet_name='全角度性能', index=False)
        # 第三类
        for case_name, case_results in third_type_results_dict.items():
            df_case = pd.DataFrame(case_results)
            df_case.to_excel(writer, sheet_name=case_name[:31], index=False)  # sheet名最长31字符