import logging
from .models import TestCase, TestCaseConfig

logger = logging.getLogger("ApiManager")

def assemble_test_cases(
    terminal_name,
    channel,
    optimal_angle_24g,
    optimal_angle_52g,
    optimal_angle_58g,
    rvr_range_2g_min,
    rvr_range_2g_max,
    rvr_step,
    iperf_cmd_tx,
    iperf_cmd_rx,
    angle_range_min,
    angle_range_max,
    angle_step,
    rvr_points_tx,
    rvr_points_rx,selected_cases
):
        # 三类测试用例组装
        assembled_cases = []

        # 第一类：单角度用例
        band_params = [
            ('2.4G', optimal_angle_24g, rvr_range_2g_min, rvr_range_2g_max),
            # ('5.2G', optimal_angle_52g, rvr_range_5g_min, rvr_range_5g_max),
            # ('5.8G', optimal_angle_58g, rvr_range_5g_min, rvr_range_5g_max),
        ]
        for band, angle, rvr_min, rvr_max in band_params:
            try:
                rvr_min_int = int(rvr_min)
                rvr_max_int = int(rvr_max)
                rvr_step_int = int(rvr_step)
            except Exception:
                print("RVR参数解析错误")
                rvr_min_int = rvr_max_int = rvr_step_int = 0

            if rvr_min_int < rvr_max_int and rvr_step_int > 0:
                if iperf_cmd_tx:
                    assembled_cases.append({
                        'type': 'single_angle',
                        'name': terminal_name,
                        'band': band,
                        'channel': channel,
                        'direction': 'Tx',
                        'angle': angle,
                        'iperf_cmd': iperf_cmd_tx,
                        'rvr_range_min': rvr_min_int,
                        'rvr_range_max': rvr_max_int,
                        'rvr_step': rvr_step_int,
                        'type_tag': 'first'
                    })
                if iperf_cmd_rx:
                    assembled_cases.append({
                        'type': 'single_angle',
                        'name': terminal_name,
                        'band': band,
                        'channel': channel,
                        'direction': 'Rx',
                        'angle': angle,
                        'iperf_cmd': iperf_cmd_rx,
                        'rvr_range_min': rvr_min_int,
                        'rvr_range_max': rvr_max_int,
                        'rvr_step': rvr_step_int,
                        'type_tag': 'first'
                    })

        # 第二类：全角度用例
        try:
            angle_min = int(angle_range_min)
            angle_max = int(angle_range_max)
            angle_step_val = int(angle_step)
        except Exception:
            angle_min = angle_max = angle_step_val = 0

        if angle_min < angle_max and angle_step_val > 0:
            if iperf_cmd_tx and len(rvr_points_tx) == len(set(rvr_points_tx)):
                assembled_cases.append({
                    'type': 'full_angle',
                    'name': terminal_name,
                    'band': '2.4G',
                    'channel': channel,
                    'direction': 'Tx',
                    'angle_min': angle_min,
                    'angle_max': angle_max,
                    'angle_step': angle_step_val,
                    'iperf_cmd': iperf_cmd_tx,
                    'rvr_points_tx': rvr_points_tx,
                    'type_tag': 'second'
                })
            if iperf_cmd_rx and len(rvr_points_rx) == len(set(rvr_points_rx)):
                assembled_cases.append({
                    'type': 'full_angle',
                    'name': terminal_name,
                    'band': '2.4G',
                    'channel': channel,
                    'direction': 'Rx',
                    'angle_min': angle_min,
                    'angle_max': angle_max,
                    'angle_step': angle_step_val,
                    'iperf_cmd': iperf_cmd_rx,
                    'rvr_points_rx': rvr_points_rx,
                    'type_tag': 'second'
                })

        # 第三类：用户选择的已有测试用例
        if isinstance(selected_cases, str):
            selected_cases = [selected_cases]
        cases = TestCase.objects.filter(id__in=selected_cases)
        case_dict = {}
        for case in cases:
            try:
                config = case.config
                base_info = {
                    'name': f"{terminal_name}_{case.name}",
                    'type': case.test_type,
                }
                if case.test_type == "single_angle":
                    if config.iperf_cmd_tx:
                        tx_case = base_info.copy()
                        tx_case.update({
                            'iperf_cmd': config.iperf_cmd_tx,
                            'direction': 'Tx',
                            'channel': config.channel,
                            'angle': config.optimal_angle_24g,
                            'rvr_range_min': config.rvr_range_min,
                            'rvr_range_max': config.rvr_range_max,
                            'rvr_step': config.rvr_step,
                            'type_tag': 'third'
                        })
                        case_dict.setdefault(case.name + "_single", []).append(tx_case)
                    if config.iperf_cmd_rx:
                        rx_case = base_info.copy()
                        rx_case.update({
                            'iperf_cmd': config.iperf_cmd_rx,
                            'direction': 'Rx',
                            'channel': config.channel,
                            'angle': config.optimal_angle_24g,
                            'rvr_range_min': config.rvr_range_min,
                            'rvr_range_max': config.rvr_range_max,
                            'rvr_step': config.rvr_step,
                            'type_tag': 'third'
                        })
                        case_dict.setdefault(case.name + "_single", []).append(rx_case)
                elif case.test_type == "full_angle":
                    if config.iperf_cmd_tx:
                        tx_case = base_info.copy()
                        tx_case.update({
                            "iperf_cmd": config.iperf_cmd_tx,
                            "direction": "Tx",
                            'channel': config.channel,
                            "angle_min": config.angle_range_min,
                            "angle_max": config.angle_range_max,
                            "angle_step": config.angle_step,
                            "rvr_points_tx": config.rvr_points_tx,
                            "type_tag": "third"
                        })
                        case_dict.setdefault(case.name + "_full", []).append(tx_case)
                    if config.iperf_cmd_rx:
                        rx_case = base_info.copy()
                        rx_case.update({
                            "iperf_cmd": config.iperf_cmd_rx,
                            "direction": "Rx",
                            'channel': config.channel,
                            "angle_min": config.angle_range_min,
                            "angle_max": config.angle_range_max,
                            "angle_step": config.angle_step,
                            "rvr_points_rx": config.rvr_points_rx,
                            "type_tag": "third"
                        })
                        case_dict.setdefault(case.name + "_full", []).append(rx_case)
            except TestCaseConfig.DoesNotExist:
                return None

        # 将第三类用例加入assembled_cases
        for v in case_dict.values():
            if len(v) == 1:
                assembled_cases.append(v[0])
            else:
                assembled_cases.append(v)

        return assembled_cases
        
