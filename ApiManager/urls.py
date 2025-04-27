from django.urls import path,re_path
from . import api_views
from django.contrib.auth import views as auth_views

urlpatterns = [
    # API 路由
    path('', api_views.index, name='api_index'),
    path('login/', api_views.login_view, name='api_login'),
    path('register/', api_views.register_view, name='api_register'),
    path('logout/', api_views.logout_view, name='api_logout'),

    # API 用例管理
    path('case/list/', api_views.case_list, name='api_case_list'),
    path('case/add/', api_views.add_case, name='api_add_case'),
    path('get_case/<int:pk>/', api_views.get_case, name='api_get_case'),
    path('edit_case/<int:pk>/', api_views.edit_case, name='api_edit_case'),
    path('delete_case/<int:pk>/', api_views.delete_case, name='api_delete_case'),
    
    # API 终端管理
    path('terminals/list', api_views.terminal_list, name='api_terminal_list'),
    path('terminals/add/', api_views.add_terminal, name='api_add_terminal'),
    path('terminals/<int:id>/', api_views.edit_terminal, name='api_edit_terminal'),
    path('terminals/<int:id>/delete/', api_views.delete_terminal, name='api_delete_terminal'),

    # API 性能测试执行和报告
    path('devices/com-ports/', api_views.get_com_ports, name='api_get_com_ports'),
    path('add_performance_test/', api_views.add_performance_test, name='api_add_performance_test'),
    path('performance/reports/list', api_views.performance_report_list, name='api_performance_report_list'),
    path('performance/reports/<int:id>/download/', api_views.download_report, name='api_download_report'),
    path('performance/reports/<int:id>/delete/', api_views.delete_report, name='api_delete_report'),
    
    
    # API 设备管理
    path('devices/list/', api_views.device_list, name='api_device_list'),
    path('devices/add/', api_views.add_device, name='api_add_device'),
    path('devices/<int:pk>/edit/', api_views.edit_device, name='api_edit_device'),
    path('devices/<int:pk>/delete/', api_views.delete_device, name='api_delete_device'),

    # 日志接口
    path('get_logs/', api_views.get_logs, name='api_get_logs'),
]
