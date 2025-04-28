from django.urls import path,re_path
from . import views
from . import api_views
from django.contrib.auth import views as auth_views

urlpatterns = [
    # 网页视图路由
    path('', views.index, name='root'),
    path('index/', views.index, name='index'),
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),

    # 密码重置路由
    path('password_reset/', auth_views.PasswordResetView.as_view(
        template_name='password_reset.html',
        email_template_name='password_reset_email.html',
        subject_template_name='password_reset_subject.txt'
    ), name='password_reset'),
    path('password_reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='password_reset_done.html'
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='password_reset_confirm.html'
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='password_reset_complete.html'
    ), name='password_reset_complete'),

    path('log_viewer/', views.log_viewer, name='log_viewer'),
    path('get_logs/', views.get_logs, name='get_logs'),


    # 用例管理
    path('case/list/', views.case_list, name='case_list'),
    path('case/add/', views.add_case, name='add_case'),
    path('edit_case/<int:pk>/', views.edit_case, name='edit_case'),
    path('delete_case/<int:pk>/', views.delete_case, name='delete_case'),
    
    # 终端管理
    path('terminals/list/', views.terminal_list, name='terminal_list'),
    path('terminals/add/', views.add_terminal, name='add_terminal'),
    path('terminals/save/', views.save_terminal, name='save_terminal'),
    path('terminals/delete/<int:pk>/', views.delete_terminal, name='delete_terminal'),
    path('terminals/edit/<int:id>/', views.edit_terminal, name='edit_terminal'),

    # 获取串口编号
    path('get_com_ports/', views.get_com_ports, name='get_com_ports'),
    path('add_performance_test/', views.add_performance_test, name='add_performance_test'),
    # 性能测试报告
    path('performance/reports/', views.performance_report_list, name='performance_report_list'),
    path('performance/reports/download/<int:id>/', views.download_report, name='download_report'),
    # 添加或修改报告删除路由
    path('performance/reports/<int:pk>/delete/', views.delete_report, name='delete_report'),
    path('performance/reports/<int:pk>/interrupt/', views.interrupt_report, name='interrupt_report'),
    path('performance/reports/progress_api/', views.progress_api, name='progress_api'),
    
    # 设备管理
    path('devices/list/', views.device_list, name='device_list'),
    path('devices/add/<str:device_type>/', views.add_or_edit_device, name='add_device'),
    path('devices/edit/<str:device_type>/', views.add_or_edit_device, name='edit_device'),
    path('devices/delete/<int:pk>/', views.delete_device, name='delete_device'),

    path('iperf_server/', views.iperf_server, name='iperf_server'),
    path('iperf/start/', views.iperf_start, name='iperf_start'),
    path('iperf/stop/', views.iperf_stop, name='iperf_stop'),
    path('iperf/status/', views.iperf_status, name='iperf_status'),
    path('iperf/log/', views.iperf_log, name='iperf_log'),

    # API 路由
    path('api/', api_views.index, name='api_index'),
    path('api/login/', api_views.login_view, name='api_login'),
    path('api/register/', api_views.register_view, name='api_register'),
    path('api/logout/', api_views.logout_view, name='api_logout'),

    # API 用例管理
    path('api/case/list/', api_views.case_list, name='api_case_list'),
    path('api/case/add/', api_views.add_case, name='api_add_case'),
    path('api/edit_case/<int:pk>/', api_views.edit_case, name='api_edit_case'),
    path('api/delete_case/<int:pk>/', api_views.delete_case, name='api_delete_case'),
    path('api/get_case/<int:pk>/', api_views.get_case, name='api_get_case'),

    # API 终端管理
    path('api/terminals/list', api_views.terminal_list, name='api_terminal_list'),
    path('api/terminals/add/', api_views.add_terminal, name='api_add_terminal'),
    path('api/terminals/<int:id>/', api_views.edit_terminal, name='api_edit_terminal'),
    path('api/terminals/<int:id>/delete/', api_views.delete_terminal, name='api_delete_terminal'),

    # API 性能测试执行和报告
    path('api/devices/com-ports/', api_views.get_com_ports, name='api_get_com_ports'),
    path('api/add_performance_test/', api_views.add_performance_test, name='api_add_performance_test'),
    path('api/performance/reports/list', api_views.performance_report_list, name='api_performance_report_list'),
    path('api/performance/reports/<int:id>/download/', api_views.download_report, name='api_download_report'),
    path('api/performance/reports/<int:id>/delete/', api_views.delete_report, name='api_delete_report'),
    
    
    # API 设备管理
    path('api/devices/list/', api_views.device_list, name='api_device_list'),
    path('api/devices/add/', api_views.add_device, name='api_add_device'),
    path('api/devices/<int:pk>/edit/', api_views.edit_device, name='api_edit_device'),
    path('api/devices/<int:pk>/delete/', api_views.delete_device, name='api_delete_device'),

    path('api/log_viewer/', api_views.get_logs, name='api_log_viewer'),
]
