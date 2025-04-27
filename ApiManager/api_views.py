import logging
import threading
import serial.tools.list_ports
from datetime import timedelta
from .models import (
    Terminal, TestCase, PerformanceReport, TestCaseConfig,Device,User
)


from django.urls import reverse
from django.utils import timezone
from django.db.models import Q, Model
from django.shortcuts import get_object_or_404
from django.contrib.auth import login as auth_login, logout as auth_logout,authenticate,get_user_model
from django.db import transaction
from django.core.cache import cache
from django.core.paginator import PageNotAnInteger, EmptyPage,Paginator
from django.http import HttpResponse, JsonResponse

from drf_yasg import openapi
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import permission_classes

from .tasks import run_performance_test_async_wrapper
from .generate_testcase import assemble_test_cases
from RVRPerformanceManager.settings import DEVICE_CONFIG
from .utils.log_console import log_message
from .utils.SerialDevice import SerialDevice

logger = logging.getLogger("ApiManager")

# 错误码定义
ERROR_CODES = {
    # 通用错误码 (1000-1999)
    1001: '用户名或密码错误',
    1002: '两次输入的密码不一致',
    1003: '用户名已存在',
    1004: '邮箱已被注册',
    1005: '用户注册失败',
    1006: '未登录',
    1007: '登录已过期',
    
    # 测试用例相关错误码 (2000-2999)
    2001: '测试用例不存在',
    2002: '测试用例创建失败',
    2003: '测试用例更新失败',
    2004: '没有权限操作此测试用例',
    2005: '测试用例参数错误',
    
    # 终端相关错误码 (3000-3999)
    3001: '终端不存在',
    3002: '终端名称已存在',
    3003: '终端创建失败',
    3004: '终端更新失败',
    3005: '终端参数错误',
    
    # 性能测试相关错误码 (4000-4999)
    4001: '性能测试不存在',
    4002: '性能测试创建失败',
    4003: '性能测试更新失败',
    4004: '性能测试参数错误',
    
    # 报告相关错误码 (5000-5999)
    5001: '报告不存在',
    5002: '报告生成失败',
    5003: '报告下载失败',
    
    # 系统错误码 (9000-9999)
    9001: '系统错误',
    9002: '设备连接失败',
}

@swagger_auto_schema(
    method='get',
    operation_description="获取终端列表",
    manual_parameters=[
        openapi.Parameter('search', openapi.IN_QUERY, description="搜索关键词", type=openapi.TYPE_STRING),
        openapi.Parameter('page', openapi.IN_QUERY, description="页码", type=openapi.TYPE_INTEGER),
        openapi.Parameter('per_page', openapi.IN_QUERY, description="每页数量", type=openapi.TYPE_INTEGER),
    ],
    responses={200: openapi.Response(description="获取成功", schema=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
            'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
            'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'terminals': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'owner': openapi.Schema(type=openapi.TYPE_STRING),
                        'notes': openapi.Schema(type=openapi.TYPE_STRING),
                        'created_at': openapi.Schema(type=openapi.TYPE_STRING),
                        'updated_at': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )),
                'pagination': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'total_items': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'total_pages': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'current_page': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'has_next': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    'has_previous': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                })
            })
        }
    ))}
)
@api_view(['GET'])
def terminal_list(request):
    """终端列表 API"""
    search_term = request.query_params.get('search', '')
    
    # 查询终端列表
    if search_term:
        terminals = Terminal.objects.filter(
            Q(name__icontains=search_term) |
            Q(owner__icontains=search_term) |
            Q(notes__icontains=search_term)
        )
    else:
        terminals = Terminal.objects.all()
    
    # 按创建时间降序排列
    terminals = terminals.order_by('-created_at')
    
    # 分页处理
    per_page = int(request.query_params.get('per_page', 10))
    page_number = int(request.query_params.get('page', 1))
    paginator = Paginator(terminals, per_page)
    
    try:
        page_obj = paginator.page(page_number)
    except PageNotAnInteger:
        page_obj = paginator.page(1)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)
    
    # 构建响应数据
    data = {
        'code': 0,
        'message': 'success',
        'data': {
            'terminals': [
                {
                    'id': terminal.id,
                    'name': terminal.name,
                    'owner': terminal.owner,
                    'notes': terminal.notes,
                    'created_at': terminal.created_at.strftime('%Y-%m-%d %H:%M:%S') if terminal.created_at else None,
                    'updated_at': terminal.updated_at.strftime('%Y-%m-%d %H:%M:%S') if terminal.updated_at else None,
                } for terminal in page_obj
            ],
            'pagination': {
                'total_items': paginator.count,
                'total_pages': paginator.num_pages,
                'current_page': page_obj.number,
                'has_next': page_obj.has_next(),
                'has_previous': page_obj.has_previous(),
            }
        }
    }
    
    return Response(data)


@swagger_auto_schema(
    method='get',
    operation_description="首页API",
    responses={200: openapi.Response(description="获取成功", schema=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
            'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息')
        }
    ))}
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def index(request):
    """首页API"""
    return Response({
        'code': 0,
        'message': 'success'
    })

@swagger_auto_schema(
    method='post',
    operation_description="用户登录API",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['username', 'password'],
        properties={
            'username': openapi.Schema(type=openapi.TYPE_STRING, description='用户名'),
            'password': openapi.Schema(type=openapi.TYPE_STRING, description='密码'),
        }
    ),
    responses={
        200: openapi.Response(description="登录成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={})
            }
        )),
        400: openapi.Response(description="登录失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
def login_view(request):
    """登录API"""
    username = request.data.get('username')
    password = request.data.get('password')
    
    user = authenticate(username=username, password=password)
    if user is not None:
        auth_login(request, user)
        logger.info(f"用户登录成功: {username}")
        return Response({
            'code': 0,
            'message': 'success',
            'data': {}
        })
    else:
        logger.warning(f"用户登录失败: {username}")
        return Response({
            'code': 1001,
            'message': ERROR_CODES[1001]
        }, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='post',
    operation_description="用户注册API",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['username', 'email', 'password1', 'password2'],
        properties={
            'username': openapi.Schema(type=openapi.TYPE_STRING, description='用户名'),
            'email': openapi.Schema(type=openapi.TYPE_STRING, description='邮箱'),
            'password1': openapi.Schema(type=openapi.TYPE_STRING, description='密码'),
            'password2': openapi.Schema(type=openapi.TYPE_STRING, description='确认密码'),
        }
    ),
    responses={
        200: openapi.Response(description="注册成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={})
            }
        )),
        400: openapi.Response(description="注册失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
def register_view(request):
    """注册API"""
    username = request.data.get('username')
    email = request.data.get('email')
    password1 = request.data.get('password1')
    password2 = request.data.get('password2')
    
    # 验证密码是否匹配
    if password1 != password2:
        return Response({
            'code': 1002,
            'message': ERROR_CODES[1002]
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 检查用户名是否已存在
    if User.objects.filter(username=username).exists():
        return Response({
            'code': 1003,
            'message': ERROR_CODES[1003]
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 检查邮箱是否已存在
    if User.objects.filter(email=email).exists():
        return Response({
            'code': 1004,
            'message': ERROR_CODES[1004]
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 创建新用户
    try:
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password1
        )
        user.save()
        logger.info(f"用户注册成功: {username}")
        return Response({
            'code': 0,
            'message': 'success',
            'data': {}
        })
    except Exception as e:
        logger.error(f"注册失败: {str(e)}")
        return Response({
            'code': 1005,
            'message': ERROR_CODES[1005]
        }, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='post',
    operation_description="用户登出API",
    responses={200: openapi.Response(description="登出成功", schema=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
            'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
            'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={})
        }
    ))}
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """登出API"""
    auth_logout(request)
    return Response({
        'code': 0,
        'message': 'success',
        'data': {}
    })

@swagger_auto_schema(
    method='get',
    operation_description="获取测试用例列表",
    manual_parameters=[
        openapi.Parameter('search', openapi.IN_QUERY, description="搜索关键词", type=openapi.TYPE_STRING),
        openapi.Parameter('page', openapi.IN_QUERY, description="页码", type=openapi.TYPE_INTEGER),
        openapi.Parameter('per_page', openapi.IN_QUERY, description="每页数量", type=openapi.TYPE_INTEGER),
    ],
    responses={
        200: openapi.Response(description="获取成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'cases': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'name': openapi.Schema(type=openapi.TYPE_STRING),
                            'test_type': openapi.Schema(type=openapi.TYPE_STRING),
                            'created_by': openapi.Schema(type=openapi.TYPE_STRING),
                            'created_at': openapi.Schema(type=openapi.TYPE_STRING),
                        }
                    )),
                    'pagination': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'total_items': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'total_pages': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'current_page': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'has_next': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                        'has_previous': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    })
                })
            }
        )),
        500: openapi.Response(description="服务器错误", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def case_list(request):
    """测试用例列表API"""
    try:
        search_term = request.query_params.get('search', '')
        
        # 查询测试用例列表
        if search_term:
            cases = TestCase.objects.filter(
                Q(name__icontains=search_term) |
                Q(test_type__icontains=search_term) |
                Q(created_by__username__icontains=search_term)
            )
        else:
            cases = TestCase.objects.all()
        
        # 按创建时间降序排列
        cases = cases.order_by('-created_at')
        
        # 分页处理
        per_page = int(request.query_params.get('per_page', 10))
        page_number = int(request.query_params.get('page', 1))
        paginator = Paginator(cases, per_page)
        
        try:
            page_obj = paginator.page(page_number)
        except PageNotAnInteger:
            page_obj = paginator.page(1)
        except EmptyPage:
            page_obj = paginator.page(paginator.num_pages)
        
        # 构建响应数据
        data = {
            'code': 0,
            'message': 'success',
            'data': {
                'cases': [
                    {
                        'id': case.id,
                        'name': case.name,
                        'iperf_cmd_tx': case.config.iperf_cmd_tx if hasattr(case, 'config') else '',
                        'iperf_cmd_rx': case.config.iperf_cmd_rx if hasattr(case, 'config') else '',
                        'test_type': case.test_type,
                        'created_by': case.created_by.username if case.created_by else None,
                        'created_at': case.created_at.strftime('%Y-%m-%d %H:%M:%S') if case.created_at else None,
                        'updated_at': case.updated_at.strftime('%Y-%m-%d %H:%M:%S') if case.updated_at else None,
                    } for case in page_obj
                ],
                'pagination': {
                    'total_items': paginator.count,
                    'total_pages': paginator.num_pages,
                    'current_page': page_obj.number,
                    'has_next': page_obj.has_next(),
                    'has_previous': page_obj.has_previous(),
                }
            }
        }
        
        return Response(data)
        
    except Exception as e:
        logger.error(f"获取测试用例列表失败: {str(e)}")
        return Response({
            'code': 9001,
            'message': ERROR_CODES[9001]
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@swagger_auto_schema(
    method='post',
    operation_description="添加测试用例",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['name', 'test_type'],
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING, description='用例名称'),
            'test_type': openapi.Schema(type=openapi.TYPE_STRING, description='测试类型'),
            'iperf_cmd_tx': openapi.Schema(type=openapi.TYPE_STRING, description='TX命令'),
            'iperf_cmd_rx': openapi.Schema(type=openapi.TYPE_STRING, description='RX命令'),
            'optimal_angle_24g': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G最佳角度'),
            'optimal_angle_52g': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G最佳角度'),
            'optimal_angle_58g': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G最佳角度'),
            'rvr_range_2g_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G衰减最小值'),
            'rvr_range_2g_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G衰减最大值'),
            'rvr_range_5g_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='5G衰减最小值'),
            'rvr_range_5g_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='5G衰减最大值'),
            'rvr_step': openapi.Schema(type=openapi.TYPE_INTEGER, description='衰减步长'),
            'turntable_angle_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台最小角度'),
            'turntable_angle_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台最大角度'),
            'turntable_step': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台步长'),
            'special_rvr_24g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='2.4G特测衰减点TX'),
            'special_rvr_24g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='2.4G特测衰减点RX'),
            'special_rvr_52g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.2G特测衰减点TX'),
            'special_rvr_52g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.2G特测衰减点RX'),
            'special_rvr_58g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.8G特测衰减点TX'),
            'special_rvr_58g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.8G特测衰减点RX'),
            'channel': openapi.Schema(type=openapi.TYPE_INTEGER, description='信道')
        }
    ),
    responses={
        200: openapi.Response(description="添加成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'case_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='用例ID')
                })
            }
        )),
        400: openapi.Response(description="添加失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_case(request):
    """添加测试用例API"""
    try:
        # 验证必填字段
        if not request.data.get('name'):
            return Response({
                'code': 2005,
                'message': '测试用例名称不能为空'
            }, status=status.HTTP_400_BAD_REQUEST)

        if not request.data.get('test_type'):
            return Response({
                'code': 2005,
                'message': '测试类型不能为空'
            }, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            # 创建测试用例
            test_case = TestCase.objects.create(
                name=request.data.get('name'),
                test_type=request.data.get('test_type'),
                created_by=request.user,
            )
            
            # 创建配置
            config = TestCaseConfig(
                test_case=test_case,
                channel=request.data.get('channel', 1),
                iperf_cmd_tx=request.data.get('iperf_cmd_tx', ''),
                iperf_cmd_rx=request.data.get('iperf_cmd_rx', '')
            )
            
            # 根据测试类型设置不同参数
            test_type = request.data.get('test_type')
            if test_type == 'single_angle':
                config.optimal_angle_24g = int(request.data.get('optimal_angle_24g', 0))
                config.optimal_angle_52g = int(request.data.get('optimal_angle_52g', 0))
                config.optimal_angle_58g = int(request.data.get('optimal_angle_58g', 0))
                config.rvr_range_min = int(request.data.get('rvr_range_2g_min', 0))
                config.rvr_range_max = int(request.data.get('rvr_range_2g_max', 0))
                config.rvr_range_5g_min = int(request.data.get('rvr_range_5g_min', 0))
                config.rvr_range_5g_max = int(request.data.get('rvr_range_5g_max', 0))
                config.rvr_step = int(request.data.get('rvr_step', 0))
            elif test_type == 'full_angle':
                config.angle_range_min = int(request.data.get('turntable_angle_min', 0))
                config.angle_range_max = int(request.data.get('turntable_angle_max', 0))
                config.angle_step = int(request.data.get('turntable_step', 0))
                
                # 处理特测衰减点
                config.rvr_points_tx = request.data.get('special_rvr_24g_tx', [])
                config.rvr_points_rx = request.data.get('special_rvr_24g_rx', [])
                config.rvr_points_52g_tx = request.data.get('special_rvr_52g_tx', [])
                config.rvr_points_52g_rx = request.data.get('special_rvr_52g_rx', [])
                config.rvr_points_58g_tx = request.data.get('special_rvr_58g_tx', [])
                config.rvr_points_58g_rx = request.data.get('special_rvr_58g_rx', [])
            
            config.save()
            logger.info(f"测试用例创建成功: {test_case.id}")
            
            return Response({
                'code': 0,
                'message': 'success',
                'data': {
                    'case_id': test_case.id
                }
            })
            
    except Exception as e:
        logger.error(f"创建测试用例失败: {str(e)}")
        return Response({
            'code': 2002,
            'message': ERROR_CODES[2002]
        }, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='get',
    operation_description="获取测试用例详情",
    manual_parameters=[
        openapi.Parameter('id', openapi.IN_PATH, description="测试用例ID", type=openapi.TYPE_INTEGER),
    ],
    responses={
        200: openapi.Response(description="获取成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'case': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'test_type': openapi.Schema(type=openapi.TYPE_STRING),
                        'iperf_cmd_tx': openapi.Schema(type=openapi.TYPE_STRING),
                        'iperf_cmd_rx': openapi.Schema(type=openapi.TYPE_STRING),
                        'optimal_angle_24g': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'optimal_angle_52g': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'optimal_angle_58g': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'rvr_range_2g_min': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'rvr_range_2g_max': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'rvr_range_5g_min': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'rvr_range_5g_max': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'rvr_step': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'turntable_angle_min': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'turntable_angle_max': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'turntable_step': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'special_rvr_24g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER)),
                        'special_rvr_24g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER)),
                        'special_rvr_52g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER)),
                        'special_rvr_52g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER)),
                        'special_rvr_58g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER)),
                        'special_rvr_58g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER)),
                        'channel': openapi.Schema(type=openapi.TYPE_INTEGER)
                    })
                })
            }
        )),
        404: openapi.Response(description="用例不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_case(request, pk):
    """获取测试用例详情API"""
    try:
        test_case = get_object_or_404(TestCase, pk=pk)
        config = test_case.config
        
        # 构建响应数据
        data = {
            'code': 0,
            'message': 'success',
            'data': {
                'case': {
                    'id': test_case.id,
                    'name': test_case.name,
                    'test_type': test_case.test_type,
                    'iperf_cmd_tx': config.iperf_cmd_tx if hasattr(test_case, 'config') else '',
                    'iperf_cmd_rx': config.iperf_cmd_rx if hasattr(test_case, 'config') else '',
                    'optimal_angle_24g': config.optimal_angle_24g if hasattr(test_case, 'config') else 0,
                    'optimal_angle_52g': config.optimal_angle_52g if hasattr(test_case, 'config') else 0,
                    'optimal_angle_58g': config.optimal_angle_58g if hasattr(test_case, 'config') else 0,
                    'rvr_range_2g_min': config.rvr_range_min if hasattr(test_case, 'config') else 0,
                    'rvr_range_2g_max': config.rvr_range_max if hasattr(test_case, 'config') else 0,
                    'rvr_range_5g_min': config.rvr_range_5g_min if hasattr(test_case, 'config') else 0,
                    'rvr_range_5g_max': config.rvr_range_5g_max if hasattr(test_case, 'config') else 0,
                    'rvr_step': config.rvr_step if hasattr(test_case, 'config') else 0,
                    'turntable_angle_min': config.angle_range_min if hasattr(test_case, 'config') else 0,
                    'turntable_angle_max': config.angle_range_max if hasattr(test_case, 'config') else 0,
                    'turntable_step': config.angle_step if hasattr(test_case, 'config') else 0,
                    'special_rvr_24g_tx': config.rvr_points_tx if hasattr(test_case, 'config') else [],
                    'special_rvr_24g_rx': config.rvr_points_rx if hasattr(test_case, 'config') else [],
                    'special_rvr_52g_tx': config.rvr_points_52g_tx if hasattr(test_case, 'config') else [],
                    'special_rvr_52g_rx': config.rvr_points_52g_rx if hasattr(test_case, 'config') else [],
                    'special_rvr_58g_tx': config.rvr_points_58g_tx if hasattr(test_case, 'config') else [],
                    'special_rvr_58g_rx': config.rvr_points_58g_rx if hasattr(test_case, 'config') else [],
                    'channel': config.channel if hasattr(test_case, 'config') else 1
                }
            }
        }
        
        return Response(data)
        
    except TestCase.DoesNotExist:
        logger.error(f"测试用例不存在: {pk}")
        return Response({
            'code': 2001,
            'message': ERROR_CODES[2001]
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"获取测试用例详情失败: {str(e)}")
        return Response({
            'code': 9001,
            'message': ERROR_CODES[9001]
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@swagger_auto_schema(
    method='post',
    operation_description="编辑测试用例",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['name', 'test_type'],
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING, description='用例名称'),
            'test_type': openapi.Schema(type=openapi.TYPE_STRING, description='测试类型'),
            'iperf_cmd_tx': openapi.Schema(type=openapi.TYPE_STRING, description='TX命令'),
            'iperf_cmd_rx': openapi.Schema(type=openapi.TYPE_STRING, description='RX命令'),
            'optimal_angle_24g': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G最佳角度'),
            'optimal_angle_52g': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G最佳角度'),
            'optimal_angle_58g': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G最佳角度'),
            'rvr_range_2g_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G衰减最小值'),
            'rvr_range_2g_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G衰减最大值'),
            'rvr_range_5g_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='5G衰减最小值'),
            'rvr_range_5g_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='5G衰减最大值'),
            'rvr_step': openapi.Schema(type=openapi.TYPE_INTEGER, description='衰减步长'),
            'turntable_angle_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台最小角度'),
            'turntable_angle_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台最大角度'),
            'turntable_step': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台步长'),
            'special_rvr_24g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='2.4G特测衰减点TX'),
            'special_rvr_24g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='2.4G特测衰减点RX'),
            'special_rvr_52g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.2G特测衰减点TX'),
            'special_rvr_52g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.2G特测衰减点RX'),
            'special_rvr_58g_tx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.8G特测衰减点TX'),
            'special_rvr_58g_rx': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(type=openapi.TYPE_INTEGER), description='5.8G特测衰减点RX'),
            'channel': openapi.Schema(type=openapi.TYPE_INTEGER, description='信道')
        }
    ),
    responses={
        200: openapi.Response(description="编辑成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'case_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='用例ID')
                })
            }
        )),
        400: openapi.Response(description="编辑失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        )),
        404: openapi.Response(description="用例不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def edit_case(request, pk):
    """编辑测试用例API"""
    try:
        # 验证必填字段
        if not request.data.get('name'):
            return Response({
                'code': 2005,
                'message': '测试用例名称不能为空'
            }, status=status.HTTP_400_BAD_REQUEST)

        if not request.data.get('test_type'):
            return Response({
                'code': 2005,
                'message': '测试类型不能为空'
            }, status=status.HTTP_400_BAD_REQUEST)

        test_case = get_object_or_404(TestCase, pk=pk)
        
        with transaction.atomic():
            # 更新测试用例基本信息
            test_case.name = request.data.get('name')
            test_case.test_type = request.data.get('test_type')
            test_case.save()
            
            # 更新或创建配置
            config = test_case.config
            if not config:
                config = TestCaseConfig(test_case=test_case)

            config.channel = int(request.POST.get('channel', config.channel))  # 更新信道字段
            config.iperf_cmd_tx = request.data.get('iperf_cmd_tx', '')
            config.iperf_cmd_rx = request.data.get('iperf_cmd_rx', '')
            
            # 根据测试类型设置不同参数
            test_type = request.data.get('test_type')
            if test_type == 'single_angle':
                config.optimal_angle_24g = int(request.data.get('optimal_angle_24g', 0))
                config.optimal_angle_52g = int(request.data.get('optimal_angle_52g', 0))
                config.optimal_angle_58g = int(request.data.get('optimal_angle_58g', 0))
                config.rvr_range_min = int(request.data.get('rvr_range_2g_min', 0))
                config.rvr_range_max = int(request.data.get('rvr_range_2g_max', 0))
                config.rvr_range_5g_min = int(request.data.get('rvr_range_5g_min', 0))
                config.rvr_range_5g_max = int(request.data.get('rvr_range_5g_max', 0))
                config.rvr_step = int(request.data.get('rvr_step', 0))
            elif test_type == 'full_angle':
                config.angle_range_min = int(request.data.get('turntable_angle_min', 0))
                config.angle_range_max = int(request.data.get('turntable_angle_max', 0))
                config.angle_step = int(request.data.get('turntable_step', 0))
                
                # 处理特测衰减点
                config.rvr_points_tx = request.data.get('special_rvr_24g_tx', [])
                config.rvr_points_rx = request.data.get('special_rvr_24g_rx', [])
                config.rvr_points_52g_tx = request.data.get('special_rvr_52g_tx', [])
                config.rvr_points_52g_rx = request.data.get('special_rvr_52g_rx', [])
                config.rvr_points_58g_tx = request.data.get('special_rvr_58g_tx', [])
                config.rvr_points_58g_rx = request.data.get('special_rvr_58g_rx', [])
            else:
                return Response({
                    'code': 2005,
                   'message': '无效的测试类型'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            config.save()
            logger.info(f"更新测试用例成功: {pk}")
            
            return Response({
                'code': 0,
                'message': 'success',
                'data': {
                    'case_id': test_case.id
                }
            })
            
    except TestCase.DoesNotExist:
        logger.error(f"测试用例不存在: {pk}")
        return Response({
            'code': 2001,
            'message': ERROR_CODES[2001]
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"更新测试用例失败: {str(e)}")
        return Response({
            'code': 2003,
            'message': ERROR_CODES[2003]
        }, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='post',
    operation_description="删除测试用例",
    responses={
        200: openapi.Response(description="删除成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={})
            }
        )),
        404: openapi.Response(description="用例不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def delete_case(request, pk):
    """删除测试用例API"""
    try:
        test_case = get_object_or_404(TestCase, pk=pk)
        test_case.delete()
        logger.info(f"删除测试用例成功: {pk}")
        return Response({
            'code': 0,
            'message': 'success',
            'data': {}
        })
    except TestCase.DoesNotExist:
        logger.error(f"测试用例不存在: {pk}")
        return Response({
            'code': 2001,
            'message': ERROR_CODES[2001]
        }, status=status.HTTP_404_NOT_FOUND)

@swagger_auto_schema(
    method='post',
    operation_description="保存终端",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['name', 'owner'],
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING, description='终端名称'),
            'owner': openapi.Schema(type=openapi.TYPE_STRING, description='责任人'),
            'notes': openapi.Schema(type=openapi.TYPE_STRING, description='备注'),
        }
    ),
    responses={
        200: openapi.Response(description="保存成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'terminal': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'owner': openapi.Schema(type=openapi.TYPE_STRING),
                        'notes': openapi.Schema(type=openapi.TYPE_STRING),
                    })
                })
            }
        )),
        400: openapi.Response(description="保存失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def save_terminal(request):
    """保存终端API"""
    name = request.data.get('name')
    owner = request.data.get('owner')
    notes = request.data.get('notes', '')
    
    # 表单验证
    if not name:
        return Response({
            'code': 3005,
            'message': '终端名称不能为空'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if not owner:
        return Response({
            'code': 3005,
            'message': '责任人不能为空'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 检查终端名称是否已存在
    if Terminal.objects.filter(name=name).exists():
        return Response({
            'code': 3002,
            'message': ERROR_CODES[3002]
        }, status=status.HTTP_400_BAD_REQUEST)
    
    try:
        # 创建终端
        terminal = Terminal.objects.create(
            name=name,
            owner=owner,
            notes=notes
        )
        
        return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'terminal': {
                    'id': terminal.id,
                    'name': terminal.name,
                    'owner': terminal.owner,
                    'notes': terminal.notes
                }
            }
        })
    except Exception as e:
        logger.error(f"创建终端失败: {str(e)}")
        return Response({
            'code': 3003,
            'message': ERROR_CODES[3003]
        }, status=status.HTTP_400_BAD_REQUEST)

@swagger_auto_schema(
    method='post',
    operation_description="添加终端",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['name', 'owner'],
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING, description='终端名称'),
            'owner': openapi.Schema(type=openapi.TYPE_STRING, description='责任人'),
            'notes': openapi.Schema(type=openapi.TYPE_STRING, description='备注'),
        }
    ),
    responses={
        200: openapi.Response(description="添加成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'terminal': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'owner': openapi.Schema(type=openapi.TYPE_STRING),
                        'notes': openapi.Schema(type=openapi.TYPE_STRING),
                    })
                })
            }
        )),
        400: openapi.Response(description="添加失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
def add_terminal(request):
    """添加终端 API"""
    name = request.data.get('name')
    owner = request.data.get('owner')
    notes = request.data.get('notes', '')
    
    # 表单验证
    if not name:
        return Response({
            'code': 3005,
            'message': '终端名称不能为空'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if not owner:
        return Response({
            'code': 3005,
            'message': '责任人不能为空'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 检查终端名称是否已存在
    if Terminal.objects.filter(name=name).exists():
        return Response({
            'code': 3002,
            'message': ERROR_CODES[3002]
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 创建新终端
    try:
        terminal = Terminal.objects.create(
            name=name,
            owner=owner,
            notes=notes
        )
        
        return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'terminal': {
                    'id': terminal.id,
                    'name': terminal.name,
                    'owner': terminal.owner,
                    'notes': terminal.notes,
                    'created_at': terminal.created_at.strftime('%Y-%m-%d %H:%M:%S') if terminal.created_at else None
                }
            }
        })
    except Exception as e:
        logger.error(f"创建终端失败: {str(e)}")
        return Response({
            'code': 3003,
            'message': ERROR_CODES[3003]
        }, status=status.HTTP_400_BAD_REQUEST)

# 编辑终端 API
@swagger_auto_schema(
    method='put',
    operation_description="编辑终端信息",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['name', 'owner'],
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING, description='终端名称'),
            'owner': openapi.Schema(type=openapi.TYPE_STRING, description='责任人'),
            'notes': openapi.Schema(type=openapi.TYPE_STRING, description='备注'),
        }
    ),
    responses={
        200: openapi.Response(description="编辑成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'terminal': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'owner': openapi.Schema(type=openapi.TYPE_STRING),
                        'notes': openapi.Schema(type=openapi.TYPE_STRING),
                    })
                })
            }
        )),
        400: openapi.Response(description="编辑失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        )),
        404: openapi.Response(description="终端不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['PUT'])
def edit_terminal(request, id):
    """编辑终端 API"""
    try:
        terminal = Terminal.objects.get(id=id)
    except Terminal.DoesNotExist:
        return Response({
            'code': 3001,
            'message': ERROR_CODES[3001]
        }, status=status.HTTP_404_NOT_FOUND)
    
    name = request.data.get('name')
    owner = request.data.get('owner')
    notes = request.data.get('notes', '')
    
    # 表单验证
    if not name:
        return Response({
            'code': 3005,
            'message': '终端名称不能为空'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    if not owner:
        return Response({
            'code': 3005,
            'message': '责任人不能为空'
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 检查终端名称是否已存在（排除当前终端）
    if Terminal.objects.filter(name=name).exclude(id=id).exists():
        return Response({
            'code': 3002,
            'message': ERROR_CODES[3002]
        }, status=status.HTTP_400_BAD_REQUEST)
    
    # 更新终端信息
    try:
        terminal.name = name
        terminal.owner = owner
        terminal.notes = notes
        terminal.save()
        return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'terminal': {
                    'id': terminal.id,
                    'name': terminal.name,
                    'owner': terminal.owner,
                    'notes': terminal.notes
                }
            }
        })
    except Exception as e:
        return Response({
            'code': 3004,
            'message': ERROR_CODES[3004]
        }, status=status.HTTP_400_BAD_REQUEST)

# 删除终端 API
@swagger_auto_schema(
    method='delete',
    operation_description="删除终端",
    responses={
        200: openapi.Response(description="删除成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息')
            }
        )),
        404: openapi.Response(description="终端不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['DELETE'])
def delete_terminal(request, id):
    """删除终端 API"""
    try:
        terminal = Terminal.objects.get(id=id)
        terminal.delete()
        return Response({'code': 0, 'message': 'success'})
    except Terminal.DoesNotExist:
        return Response({
            'code': 3001,
            'message': ERROR_CODES[3001]
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({
            'code': 3004,
            'message': ERROR_CODES[3004]
        }, status=status.HTTP_400_BAD_REQUEST)

# 性能报告列表 API
@swagger_auto_schema(
    method='get',
    operation_description="获取性能报告列表",
    manual_parameters=[
        openapi.Parameter('search', openapi.IN_QUERY, description="搜索关键词", type=openapi.TYPE_STRING),
        openapi.Parameter('page', openapi.IN_QUERY, description="页码", type=openapi.TYPE_INTEGER),
        openapi.Parameter('per_page', openapi.IN_QUERY, description="每页数量", type=openapi.TYPE_INTEGER),
    ],
    responses={
        200: openapi.Response(description="获取成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'reports': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                            'title': openapi.Schema(type=openapi.TYPE_STRING),
                            'result': openapi.Schema(type=openapi.TYPE_STRING),
                            'status': openapi.Schema(type=openapi.TYPE_STRING),
                            'created_by': openapi.Schema(type=openapi.TYPE_STRING),
                            'created_at': openapi.Schema(type=openapi.TYPE_STRING),
                        }
                    )),
                    'pagination': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'total_items': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'total_pages': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'current_page': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'has_next': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                        'has_previous': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    })
                })
            }
        )),
        500: openapi.Response(description="服务器错误", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['GET'])
def performance_report_list(request):
    """性能报告列表 API"""
    try:
        search_query = request.query_params.get('search', '')
        reports = PerformanceReport.objects.all().order_by('-created_at')

        if search_query:
            reports = reports.filter(
                Q(title__icontains=search_query) |
                Q(result__icontains=search_query) |
                Q(created_by__username__icontains=search_query)
            )

        # 分页处理
        per_page = int(request.query_params.get('per_page', 10))
        page_number = int(request.query_params.get('page', 1))
        paginator = Paginator(reports, per_page)
        
        try:
            page_obj = paginator.page(page_number)
        except PageNotAnInteger:
            page_obj = paginator.page(1)
        except EmptyPage:
            page_obj = paginator.page(paginator.num_pages)

        # 构建响应数据
        # 构建响应数据
        import os
        data = {
            'code': 0,
            'message': 'success',
            'data': {
                'reports': [
                    {
                        'id': report.id,
                        'title': f"{getattr(report, 'title', '')}_{os.path.splitext(os.path.basename(report.file_path))[0] if report.file_path else ''}",
                        'result': report.result,
                        'status': report.status,
                        'error_message': report.error_message,
                        'created_by': report.created_by.username if report.created_by else None,
                        'created_at': report.created_at.strftime('%Y-%m-%d %H:%M:%S') if report.created_at else None,
                    } for report in page_obj
                ],
                'pagination': {
                    'total_items': paginator.count,
                    'total_pages': paginator.num_pages,
                    'current_page': page_obj.number,
                    'has_next': page_obj.has_next(),
                    'has_previous': page_obj.has_previous(),
                }
            }
        }
        
        return Response(data)
        
    except Exception as e:
        logger.error(f"获取性能报告列表失败: {str(e)}")
        return Response({
            'code': 9001,
            'message': ERROR_CODES[9001]
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# 下载报告 API
@swagger_auto_schema(
    method='get',
    operation_description="下载性能测试报告",
    responses={
        200: openapi.Response(description="下载成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'report': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'title': openapi.Schema(type=openapi.TYPE_STRING),
                        'result': openapi.Schema(type=openapi.TYPE_STRING),
                        'remarks': openapi.Schema(type=openapi.TYPE_STRING),
                        'file_url': openapi.Schema(type=openapi.TYPE_STRING, description='报告文件下载URL'),
                        'created_at': openapi.Schema(type=openapi.TYPE_STRING)
                    })
                })
            }
        )),
        404: openapi.Response(description="报告不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        )),
        500: openapi.Response(description="服务器错误", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['GET'])
def download_report(request, id):
    """下载报告 API"""
    try:
        report = PerformanceReport.objects.get(id=id)
        
        # 检查报告文件是否存在
        if not report.file_path:
            return Response({
                'code': 5003,
                'message': ERROR_CODES[5003]
            }, status=status.HTTP_404_NOT_FOUND)
        
        # print(report.file_path)

        # # 构建报告文件下载URL
        # file_url = request.build_absolute_uri(report.file_path.url)
       # 构建报告文件下载URL
        import os
        file_path = report.file_path
        file_name = os.path.basename(file_path)
        with open(file_path, 'rb') as f:
            response = HttpResponse(
                f.read(),
                content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
            response['Content-Disposition'] = f'attachment; filename="{file_name}"'
            return response
        
    except PerformanceReport.DoesNotExist:
        logger.error(f"报告不存在: {id}")
        return Response({
            'code': 5001,
            'message': ERROR_CODES[5001]
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        logger.error(f"下载报告失败: {str(e)}")
        return Response({
            'code': 5003,
            'message': ERROR_CODES[5003]
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# 删除报告 API
@swagger_auto_schema(
    method='delete',
    operation_description="删除性能测试报告",
    responses={
        200: openapi.Response(description="删除成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息')
            }
        )),
        404: openapi.Response(description="报告不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['DELETE'])
def delete_report(request, id):
    """删除报告 API"""
    try:
        report = PerformanceReport.objects.get(id=id)
        report.delete()
        return Response({'code': 0, 'message': 'success'})
    except PerformanceReport.DoesNotExist:
        return Response({
            'code': 5001,
            'message': ERROR_CODES[5001]
        }, status=status.HTTP_404_NOT_FOUND)
    except Exception as e:
        return Response({
            'code': 5002,
            'message': ERROR_CODES[5002]
        }, status=status.HTTP_400_BAD_REQUEST)

# 添加性能测试 API
@swagger_auto_schema(
    method='post',
    operation_description="添加性能测试",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['terminal_id', 'com_port', 'baud_rate'],
        properties={
            'terminal_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='终端ID'),
            'com_port': openapi.Schema(type=openapi.TYPE_STRING, description='串口设备路径'),
            'channel': openapi.Schema(type=openapi.TYPE_INTEGER, description='信道'),
            'baud_rate': openapi.Schema(type=openapi.TYPE_INTEGER, description='串口波特率'),
            'wifi_ssid': openapi.Schema(type=openapi.TYPE_STRING, description='WiFi网络名称'),
            'wifi_password': openapi.Schema(type=openapi.TYPE_STRING, description='WiFi密码'),
            'test_duration': openapi.Schema(type=openapi.TYPE_INTEGER, description='测试持续时间(秒)'),
            'optimal_angle_24g': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G最佳角度'),
            'optimal_angle_52g': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G最佳角度'),
            'optimal_angle_58g': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G最佳角度'),
            'rvr_range_2g_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G RVR衰减最小值'),
            'rvr_range_2g_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G RVR衰减最大值'),
            'rvr_range_5g_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='5G RVR衰减最小值'),
            'rvr_range_5g_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='5G RVR衰减最大值'),
            'rvr_step': openapi.Schema(type=openapi.TYPE_INTEGER, description='RVR衰减步长'),
            'turntable_angle_min': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台最小角度'),
            'turntable_angle_max': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台最大角度'),
            'turntable_step': openapi.Schema(type=openapi.TYPE_INTEGER, description='转台角度步长'),
            'special_rvr_24g_tx_1': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Tx特测衰减点1'),
            'special_rvr_24g_tx_2': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Tx特测衰减点2'),
            'special_rvr_24g_tx_3': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Tx特测衰减点3'),
            'special_rvr_24g_tx_4': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Tx特测衰减点4'),
            'special_rvr_24g_rx_1': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Rx特测衰减点1'),
            'special_rvr_24g_rx_2': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Rx特测衰减点2'),
            'special_rvr_24g_rx_3': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Rx特测衰减点3'),
            'special_rvr_24g_rx_4': openapi.Schema(type=openapi.TYPE_INTEGER, description='2.4G Rx特测衰减点4'),
            'special_rvr_52g_tx_1': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Tx特测衰减点1'),
            'special_rvr_52g_tx_2': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Tx特测衰减点2'),
            'special_rvr_52g_tx_3': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Tx特测衰减点3'),
            'special_rvr_52g_tx_4': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Tx特测衰减点4'),
            'special_rvr_52g_rx_1': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Rx特测衰减点1'),
            'special_rvr_52g_rx_2': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Rx特测衰减点2'),
            'special_rvr_52g_rx_3': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Rx特测衰减点3'),
            'special_rvr_52g_rx_4': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.2G Rx特测衰减点4'),
            'special_rvr_58g_tx_1': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Tx特测衰减点1'),
            'special_rvr_58g_tx_2': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Tx特测衰减点2'),
            'special_rvr_58g_tx_3': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Tx特测衰减点3'),
            'special_rvr_58g_tx_4': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Tx特测衰减点4'),
            'special_rvr_58g_rx_1': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Rx特测衰减点1'),
            'special_rvr_58g_rx_2': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Rx特测衰减点2'),
            'special_rvr_58g_rx_3': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Rx特测衰减点3'),
            'special_rvr_58g_rx_4': openapi.Schema(type=openapi.TYPE_INTEGER, description='5.8G Rx特测衰减点4'),
            'iperf_cmd_tx': openapi.Schema(type=openapi.TYPE_STRING, description='iperf Tx命令'),
            'iperf_cmd_rx': openapi.Schema(type=openapi.TYPE_STRING, description='iperf Rx命令'),
            'test_case': openapi.Schema(
                type=openapi.TYPE_ARRAY,
                items=openapi.Items(type=openapi.TYPE_INTEGER),
                description='选择的测试用例ID数组'
            ),
            'remarks': openapi.Schema(type=openapi.TYPE_STRING, description='测试备注信息'),
            'version': openapi.Schema(type=openapi.TYPE_STRING, description='测试版本号')
        }
    ),
    responses={
        200: openapi.Response(
            description="添加成功",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                    'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                    'data': openapi.Schema(
                        type=openapi.TYPE_OBJECT,
                        properties={
                            'test_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='测试ID'),
                            'redirect_url': openapi.Schema(type=openapi.TYPE_STRING, description='报告列表跳转URL')
                        }
                    )
                }
            )
        ),
        400: openapi.Response(
            description="添加失败",
            schema=openapi.Schema(
                type=openapi.TYPE_OBJECT,
                properties={
                    'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                    'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
                }
            )
        )
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_performance_test(request):
    """添加性能测试API"""
    terminals = Terminal.objects.all()
    test_cases = TestCase.objects.all()  # 可选用例

    if request.method == 'POST':
        try:
            import json
            # data = json.loads(request.body)
            data = request.data
            version = request.POST.get('version', 'V1.0.0')  # 获取版本号，默认为V1.0.0
        except Exception as e:
            return JsonResponse({'success': False, 'message': '参数解析失败: ' + str(e)}, status=400)

        # 从POST数据中提取参数；通过终端id获取到终端名称
        terminal_id = request.data.get('terminal_id')
        print(terminal_id)
        terminal_name = Terminal.objects.get(id=terminal_id).name
        # 串口编号+波特率，用于连接并操作门锁，发送指令，控制门锁
        com_port = data.get('com_port')
        baud_rate = data.get('baud_rate')
        # 用于连接串口后执行的iperf命令
        if terminal_id is None or com_port is None:
            return JsonResponse({'success': False, 'message': 'COM串口或待测终端不能为空'}, status=400)

        channel = data.get('channel', 11)

        # wifi名称和密码，用于连接wifi(暂无用处)
        wifi_ssid = data.get('wifi_ssid')
        wifi_password = data.get('wifi_password')
        # 暂时无用
        test_duration = data.get('test_duration')
        # 这个备注是执行此次性能测试的备注信息，可以在报告列表展示，需要写入性能测试报告
        remarks = data.get('remarks', '')
        # 最优性能角度
        optimal_angle_24g = data.get('optimal_angle_24g')
        # 5G的最优性能角度(预留不用)
        optimal_angle_52g = data.get('optimal_angle_52g')
        optimal_angle_58g = data.get('optimal_angle_58g')

        # 用于连接串口后执行的iperf命令
        iperf_cmd_tx = data.get('iperf_cmd_tx')
        iperf_cmd_rx = data.get('iperf_cmd_rx')

        # RVR衰减范围
        rvr_range_2g_min = int(data.get('rvr_range_2g_min'))
        rvr_range_2g_max = int(data.get('rvr_range_2g_max'))
        # RVR衰减步进
        rvr_step = int(data.get('rvr_step'))

        # 5G的RVR衰减范围（预留不用）
        rvr_range_5g_min = data.get('rvr_range_5g_min')
        rvr_range_5g_max = data.get('rvr_range_5g_max')

        # 获取转台全角度的配置
        angle_range_min = data.get('turntable_angle_min')
        angle_range_max = data.get('turntable_angle_max')
        angle_step = data.get('turntable_step')

        # 获取每个信号的Tx/Rx的特测衰减点(2.4G)
        rvr_points_tx = []
        rvr_points_rx = []
        for i in range(1, 5):
            tx_val = data.get(f'special_rvr_24g_tx_{i}')
            rx_val = data.get(f'special_rvr_24g_rx_{i}')
            if tx_val:
                rvr_points_tx.append(int(tx_val))
            if rx_val:
                rvr_points_rx.append(int(rx_val))

        # 5.2G\5.8G的Tx/Rx的特测衰减点（预留无用）
        rvr_points_52g_tx = []
        rvr_points_52g_rx = []
        rvr_points_58g_tx = []
        rvr_points_58g_rx = []
        for i in range(1, 5):
            tx_val = data.get(f'special_rvr_52g_tx_{i}')
            rx_val = data.get(f'special_rvr_52g_rx_{i}')
            if tx_val:
                rvr_points_52g_tx.append(int(tx_val))
            if rx_val:
                rvr_points_52g_rx.append(int(rx_val))

        for i in range(1, 5):
            tx_val = data.get(f'special_rvr_58g_tx_{i}')
            rx_val = data.get(f'special_rvr_58g_rx_{i}')
            if tx_val:
                rvr_points_58g_tx.append(int(tx_val))
            if rx_val:
                rvr_points_58g_rx.append(int(rx_val))

        # 获取选择的用例
        selected_cases = data.get('test_case', [])

        # 组装测试用例集合（举例）;完成单角度测试用例
        assembled_cases = assemble_test_cases(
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
            rvr_points_rx,
            selected_cases
        )

        if not assembled_cases:
            return JsonResponse({'success': False, 'message': '当前没有可用的测试用例'})

        # 分类，将三类用例分开,分别为单角度、全角度、模板
        first_type_cases = []
        second_type_cases = []
        third_type_cases = []

        for case in assembled_cases:
            # 兼容case为dict或list（第三类用例可能是list，包含Tx和Rx）
            if isinstance(case, dict):
                if case.get('type_tag') == 'first':
                    first_type_cases.append(case)
                elif case.get('type_tag') == 'second':
                    second_type_cases.append(case)
                else:
                    third_type_cases.append(case)
            elif isinstance(case, list):
                # 递归处理list内的每个元素
                for sub_case in case:
                    if sub_case.get('type_tag') == 'first':
                        first_type_cases.append(sub_case)
                    elif sub_case.get('type_tag') == 'second':
                        second_type_cases.append(sub_case)
                    else:
                        third_type_cases.append(sub_case)

        # 创建报告记录
        report = PerformanceReport.objects.create(
            title=terminal_name,
            version=version,  # 新增版本号字段
            result='待测试',
            status='0',  # 确保status字段也被设置为 0
            created_by=request.user,
            remarks=remarks,
            created_at=timezone.now()+ timedelta(hours=8),
            # 其它字段
        )

        # 获取转台、衰减器配置
        turn_config = DEVICE_CONFIG['turntable']
        rf_config = DEVICE_CONFIG['rfmatrix']

        device_cofnig = Device.objects.all()
        for device in device_cofnig:
            if device.device_type == 'turntable':
                turn_ip_address = device.ip_address
                turn_port = device.port
            elif device.device_type == 'rfmatrix':
                rf_ip_address = device.ip_address
                rf_port = device.port

        # 如果前端未录入转台、衰减器的IP和端口，则使用默认配置
        try:
            turn_ip_address = turn_ip_address
            turn_port = turn_port
            rf_ip_address = rf_ip_address
            rf_port = rf_port
        except Exception:
            turn_ip_address = turn_config['ip']
            turn_port = turn_config['port']
            rf_ip_address = rf_config['ip']
            rf_port = rf_config['port']

        log_message("INFO",f"转台IP：{turn_ip_address}，转台端口：{turn_port}")
        log_message("INFO",f"衰减器IP：{rf_ip_address}，衰减器端口：{rf_port}")
        log_message("INFO",f"终端串口：{com_port}，终端波特率：{baud_rate}")

        # 获取当前网络本机ip(作为iperf3服务地址)及网关ip地址
        iperf_server_ip = SerialDevice.get_local_ip()
        log_message("INFO",f"iperf服务器ip地址：{iperf_server_ip}")
        router_gateway_ip = SerialDevice.get_default_gateway()
        log_message("INFO",f"路由器网关：{router_gateway_ip}")
        # 服务配置
        device_config = {
            'turn_ip': turn_ip_address,
            'turn_port': turn_port,
            'rf_ip': rf_ip_address,
            'rf_port': rf_port,
            'com_port': com_port,
            'baud_rate': baud_rate,
            'iperf_server_ip':iperf_server_ip,
            'router_gateway_ip':router_gateway_ip
        }

        # 启动后台线程执行任务
        t = threading.Thread(
            target=run_performance_test_async_wrapper,
            args=(report.id, first_type_cases, second_type_cases, third_type_cases, device_config)
        )
        t.start()

    return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'test_id': report.id
                #'redirect_url': reverse('performance_report_list')
            }
        })


# 获取COM口列表 API
@swagger_auto_schema(
    method='get',
    operation_description="获取可用的COM口列表",
    responses={
        200: openapi.Response(description="获取成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'ports': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(
                        type=openapi.TYPE_STRING
                    )),
                    'default_port': openapi.Schema(type=openapi.TYPE_STRING)
                })
            }
        )),
        500: openapi.Response(description="获取失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='错误码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['GET'])
def get_com_ports(request):
    """获取COM口列表 API"""
    try:
        # 获取所有可用的COM口
        com_ports = serial.tools.list_ports.comports()
        ports = [port.device for port in com_ports]
        return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'ports': ports,
                'default_port': ports[0] if ports else None
            }
        })
    except Exception as e:
        return Response({
            'code': 9002,
            'message': ERROR_CODES[9002]
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# 设备列表 API
@swagger_auto_schema(
    method='get',
    operation_description="获取设备列表",
    manual_parameters=[
        openapi.Parameter('device_type', openapi.IN_QUERY, description="设备类型", type=openapi.TYPE_STRING),
        openapi.Parameter('page', openapi.IN_QUERY, description="页码", type=openapi.TYPE_INTEGER),
        openapi.Parameter('per_page', openapi.IN_QUERY, description="每页数量", type=openapi.TYPE_INTEGER),
    ],
    responses={200: openapi.Response(description="获取成功", schema=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        properties={
            'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
            'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
            'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                'devices': openapi.Schema(type=openapi.TYPE_ARRAY, items=openapi.Items(
                    type=openapi.TYPE_OBJECT,
                    properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'device_type': openapi.Schema(type=openapi.TYPE_STRING),
                        'ip_address': openapi.Schema(type=openapi.TYPE_STRING),
                        'port': openapi.Schema(type=openapi.TYPE_STRING),
                        'created_at': openapi.Schema(type=openapi.TYPE_STRING),
                        'updated_at': openapi.Schema(type=openapi.TYPE_STRING),
                    }
                )),
                'pagination': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'total_items': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'total_pages': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'current_page': openapi.Schema(type=openapi.TYPE_INTEGER),
                    'has_next': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                    'has_previous': openapi.Schema(type=openapi.TYPE_BOOLEAN),
                })
            })
        }
    ))}
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def device_list(request):
    """设备列表 API"""
    device_type = request.query_params.get('device_type', '')
    
    # 查询设备列表
    if device_type:
        devices = Device.objects.filter(device_type__icontains=device_type)
    else:
        devices = Device.objects.all()
    
    # 按ID升序排列
    devices = devices.order_by('id')
    
    # 分页处理
    per_page = int(request.query_params.get('per_page', 10))
    page_number = int(request.query_params.get('page', 1))
    paginator = Paginator(devices, per_page)
    page_obj = paginator.get_page(page_number)
    
    # 构建响应数据
    data = {
        'code': 0,
        'message': 'success',
        'data': {
            'devices': [
                {
                    'id': device.id,
                    'name': device.name,
                    'device_type': device.device_type,
                    'ip_address': device.ip_address,
                    'port': device.port,
                    'created_at': device.created_at.strftime('%Y-%m-%d %H:%M:%S') if device.created_at else None,
                    'updated_at': device.updated_at.strftime('%Y-%m-%d %H:%M:%S') if device.updated_at else None,
                } for device in page_obj
            ],
            'pagination': {
                'total_items': paginator.count,
                'total_pages': paginator.num_pages,
                'current_page': page_obj.number,
                'has_next': page_obj.has_next(),
                'has_previous': page_obj.has_previous(),
            }
        }
    }
    
    return Response(data)

# 添加设备 API
@swagger_auto_schema(
    method='post',
    operation_description="添加设备",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['name', 'device_type', 'ip_address', 'port'],
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING, description='设备名称'),
            'device_type': openapi.Schema(type=openapi.TYPE_STRING, description='设备类型'),
            'ip_address': openapi.Schema(type=openapi.TYPE_STRING, description='IP地址'),
            'port': openapi.Schema(type=openapi.TYPE_STRING, description='端口号'),
        }
    ),
    responses={
        200: openapi.Response(description="添加成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'device': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'device_type': openapi.Schema(type=openapi.TYPE_STRING),
                        'ip_address': openapi.Schema(type=openapi.TYPE_STRING),
                        'port': openapi.Schema(type=openapi.TYPE_STRING),
                    })
                })
            }
        )),
        400: openapi.Response(description="添加失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_device(request):
    """添加设备 API"""
    try:
        name = request.data.get('name')
        device_type = request.data.get('device_type')
        ip_address = request.data.get('ip_address')
        port = request.data.get('port')
        
        # 检查设备名称是否已存在
        if Device.objects.filter(name=name).exists():
            return Response({
                'code': 6001,
                'message': '设备名称已存在'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 创建新设备
        device = Device.objects.create(
            name=name,
            device_type=device_type,
            ip_address=ip_address,
            port=port
        )
        
        return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'device': {
                    'id': device.id,
                    'name': device.name,
                    'device_type': device.device_type,
                    'ip_address': device.ip_address,
                    'port': device.port,
                }
            }
        })
    except Exception as e:
        logger.error(f"添加设备失败: {str(e)}")
        return Response({
            'code': 6002,
            'message': f'添加设备失败: {str(e)}'
        }, status=status.HTTP_400_BAD_REQUEST)

# 编辑设备 API
@swagger_auto_schema(
    method='post',
    operation_description="编辑设备",
    request_body=openapi.Schema(
        type=openapi.TYPE_OBJECT,
        required=['name', 'device_type', 'ip_address', 'port'],
        properties={
            'name': openapi.Schema(type=openapi.TYPE_STRING, description='设备名称'),
            'device_type': openapi.Schema(type=openapi.TYPE_STRING, description='设备类型'),
            'ip_address': openapi.Schema(type=openapi.TYPE_STRING, description='IP地址'),
            'port': openapi.Schema(type=openapi.TYPE_STRING, description='端口号'),
        }
    ),
    responses={
        200: openapi.Response(description="编辑成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'device': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                        'id': openapi.Schema(type=openapi.TYPE_INTEGER),
                        'name': openapi.Schema(type=openapi.TYPE_STRING),
                        'device_type': openapi.Schema(type=openapi.TYPE_STRING),
                        'ip_address': openapi.Schema(type=openapi.TYPE_STRING),
                        'port': openapi.Schema(type=openapi.TYPE_STRING),
                    })
                })
            }
        )),
        400: openapi.Response(description="编辑失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        )),
        404: openapi.Response(description="设备不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def edit_device(request, pk):
    """编辑设备 API"""
    try:
        device = get_object_or_404(Device, pk=pk)
        
        name = request.data.get('name')
        device_type = request.data.get('device_type')
        ip_address = request.data.get('ip_address')
        port = request.data.get('port')
        
        # 检查设备名称是否已存在（排除当前设备）
        if Device.objects.filter(name=name).exclude(pk=pk).exists():
            return Response({
                'code': 6001,
                'message': '设备名称已存在'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # 更新设备信息
        device.name = name
        device.device_type = device_type
        device.ip_address = ip_address
        device.port = port
        device.save()
        
        return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'device': {
                    'id': device.id,
                    'name': device.name,
                    'device_type': device.device_type,
                    'ip_address': device.ip_address,
                    'port': device.port,
                }
            }
        })
    except Exception as e:
        logger.error(f"编辑设备失败: {str(e)}")
        return Response({
            'code': 6003,
            'message': f'编辑设备失败: {str(e)}'
        }, status=status.HTTP_400_BAD_REQUEST)

# 删除设备 API
@swagger_auto_schema(
    method='delete',
    operation_description="删除设备",
    responses={
        200: openapi.Response(description="删除成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息')
            }
        )),
        404: openapi.Response(description="设备不存在", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_device(request, pk):
    """删除设备 API"""
    try:
        device = get_object_or_404(Device, pk=pk)
        device.delete()
        return Response({
            'code': 0,
            'message': 'success'
        })
    except Exception as e:
        logger.error(f"删除设备失败: {str(e)}")
        return Response({
            'code': 6004,
            'message': f'删除设备失败: {str(e)}'
        }, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='get',
    operation_description="获取实时日志",
    responses={
        200: openapi.Response(description="获取成功", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='消息'),
                'data': openapi.Schema(type=openapi.TYPE_OBJECT, properties={
                    'logs': openapi.Schema(
                        type=openapi.TYPE_ARRAY,
                        items=openapi.Items(type=openapi.TYPE_STRING),
                        description='日志内容列表'
                    ),
                    'last_update': openapi.Schema(
                        type=openapi.TYPE_STRING,
                        description='最后更新时间'
                    )
                })
            }
        )),
        500: openapi.Response(description="获取失败", schema=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'code': openapi.Schema(type=openapi.TYPE_INTEGER, description='状态码'),
                'message': openapi.Schema(type=openapi.TYPE_STRING, description='错误消息')
            }
        ))
    }
)
@api_view(['GET'])
def get_logs(request):
    """获取实时日志API"""
    try:
        # 从缓存获取日志数据
        logs = cache.get('recent_logs', [{"timestamp":"2025-04-25 17:00:01","level":"INFO","message":"测试日志001"}])
        
        if not logs:
            return Response({
                'code': 9001,
                'message': '暂无日志数据'
            }, status=status.HTTP_404_NOT_FOUND)
        
        return Response({
            'code': 0,
            'message': 'success',
            'data': {
                'logs': logs[-100:],  # 返回最近100条日志
                'last_update': timezone.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        })
        
    except Exception as e:
        logger.error(f"获取日志失败: {str(e)}")
        return Response({
            'code': 9001,
            'message': ERROR_CODES[9001]
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
