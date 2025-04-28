import os
import logging

from pandas import ExcelWriter
from datetime import datetime,timedelta

from ApiManager.utils.log_console import log_message

from .models import PerformanceReport
from .test_runners import save_single_angle_report, save_full_angle_report, save_mixed_angle_report, TestInterrupted


logger = logging.getLogger('ApiManager')

def run_performance_test_async(report_id, first_type_cases, second_type_cases, third_type_cases, device_config):
    """异步执行性能测试，先给report写一个状态进行中，待任务执行完后再更新状态"""
    report = PerformanceReport.objects.get(id=report_id)
    # 1. 生成报告
    reports_dir = os.path.join(os.getcwd(), 'reports')
    if not os.path.exists(reports_dir):
        os.makedirs(reports_dir)
    now_str = datetime.now().strftime('%H%M%S')
    excel_file = os.path.join(reports_dir, f'test_results_{now_str}.xlsx')

    try:
        report.status = "1"
        report.result = "进行中"
        report.save()

        with ExcelWriter(excel_file, engine='xlsxwriter') as writer:
            # 2. 开始执行测试
            if first_type_cases:
                save_single_angle_report(first_type_cases, writer, device_config,report_id)
            if second_type_cases:
                save_full_angle_report(second_type_cases, writer, device_config)
            if third_type_cases:
                save_mixed_angle_report(third_type_cases, writer, device_config)

        # 3. 更新报告状态
        report.refresh_from_db()  # 刷新，获取test_runners.py里可能的状态变更
        if report.status not in ['3', '4']:  # 3=失败, 4=已中止
            report.status = '2'
            report.result = "已完成"
            report.progress = 100
        report.file_path = excel_file
        local_time = report.created_at + timedelta(hours=8)
        report.created_at = local_time
        report.save()
    # except TestInterrupted:
    #     report.status = '4'
    #     report.result = "已中止"
    #     report.file_path = excel_file
    #     local_time = report.created_at + timedelta(hours=8)
    #     report.created_at = local_time
    #     report.save(update_fields=['status','result','file_path','created_at'])
    except Exception as e:
        logger.error(e)
        report.status = '3'
        report.error_message = str(e)
        report.save()

def run_performance_test_async_wrapper(report_id, first_type_cases, second_type_cases, third_type_cases, device_config):
    """异步执行性能测试的包装器，用于捕获异常并更新报告状态"""
    try:
        run_performance_test_async(
            report_id, first_type_cases, second_type_cases, third_type_cases, device_config
        )
    except Exception as e:
        # 如果主流程异常，确保报告状态被设置为 failed
        report = PerformanceReport.objects.get(id=report_id)
        report.status = '3'
        report.error_message = str(e)
        report.save()
