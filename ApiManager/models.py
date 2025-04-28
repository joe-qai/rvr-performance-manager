from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

# 直接继承 AbstractUser
class User(AbstractUser):
    """自定义用户模型"""
    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'

class PerformanceTest(models.Model):
    STATUS_CHOICES = [
        ('0', '待执行'),
        ('1', '执行中'),
        ('2', '已完成'),
        ('3', '已失败'),
    ]
    
    terminal = models.ForeignKey('Terminal', on_delete=models.CASCADE)
    com_port = models.CharField('COM端口', max_length=20)
    baud_rate = models.IntegerField('波特率', default=115200)
    wifi_ssid = models.CharField('WiFi名称', max_length=30)
    wifi_password = models.CharField('WiFi密码', max_length=30)
    test_cases = models.ManyToManyField('TestCase', through='TestExecution')
    status = models.CharField('状态', max_length=20, choices=STATUS_CHOICES, default='0')
    created_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)
    remarks = models.TextField('备注', blank=True)

    class Meta:
        db_table = 'ApiManager_performancetest'  # 显式指定表名
        verbose_name = '性能测试'
        verbose_name_plural = '性能测试'

class TestCase(models.Model):
    """测试用例基础信息"""
    TEST_TYPE_CHOICES = (
        ('single_angle', '单角度RvR测试'),
        ('full_angle', '全角度RvR测试'),
    )
    
    name = models.CharField(max_length=100, verbose_name="用例名称")
    test_type = models.CharField(max_length=20, choices=TEST_TYPE_CHOICES, verbose_name="测试类型")
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="创建者")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    
    class Meta:
        verbose_name = "测试用例"
        verbose_name_plural = "测试用例"

class TestCaseConfig(models.Model):
    """测试用例配置"""
    test_case = models.OneToOneField(TestCase, on_delete=models.CASCADE, related_name='config')
    
    # 通用配置
    channel = models.IntegerField(default=11, verbose_name="信道")  # 新增信道字段
    iperf_cmd_tx = models.CharField(max_length=255, verbose_name="iperf TX命令")
    iperf_cmd_rx = models.CharField(max_length=255, verbose_name="iperf RX命令")
    
    # 单角度测试配置
    optimal_angle_24g = models.IntegerField(default=0, verbose_name="最优角度(2.4G)")
    optimal_angle_52g = models.IntegerField(default=0, verbose_name="最优角度(5.2G)")
    optimal_angle_58g = models.IntegerField(default=0, verbose_name="最优角度(5.8G)")
    
    rvr_range_min = models.IntegerField(null=True, blank=True, verbose_name="RvR衰减最小值(dBm)")
    rvr_range_max = models.IntegerField(null=True, blank=True, verbose_name="RvR衰减最大值(dBm)")
    rvr_range_5g_min = models.IntegerField(null=True, blank=True, verbose_name="RvR衰减最小值(5G dBm)")
    rvr_range_5g_max = models.IntegerField(null=True, blank=True, verbose_name="RvR衰减最大值(5G dBm)")
    rvr_step = models.IntegerField(null=True, blank=True, verbose_name="RvR衰减步进(dBm)")
    
    # 全角度测试配置
    angle_range_min = models.IntegerField(null=True, blank=True, verbose_name="角度范围最小值(度)")
    angle_range_max = models.IntegerField(null=True, blank=True, verbose_name="角度范围最大值(度)")
    angle_step = models.IntegerField(null=True, blank=True, verbose_name="角度步进(度)")
    
    # 特测衰减点配置 (用于全角度模式)
    rvr_points_tx = models.JSONField(default=list, verbose_name="TX RvR衰减点列表")
    rvr_points_rx = models.JSONField(default=list, verbose_name="RX RvR衰减点列表")
    rvr_points_52g_tx = models.JSONField(default=list, verbose_name="5.2G TX RvR衰减点列表")
    rvr_points_52g_rx = models.JSONField(default=list, verbose_name="5.2G RX RvR衰减点列表")
    rvr_points_58g_tx = models.JSONField(default=list, verbose_name="5.8G TX RvR衰减点列表")
    rvr_points_58g_rx = models.JSONField(default=list, verbose_name="5.8G RX RvR衰减点列表")
    
    class Meta:
        verbose_name = "测试用例配置"
        verbose_name_plural = "测试用例配置"



class Terminal(models.Model):
    """终端设备模型"""
    name = models.CharField(max_length=100, verbose_name="终端名称")
    owner = models.CharField(max_length=50, verbose_name="责任人")
    notes = models.TextField(blank=True, null=True, verbose_name="备注")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        db_table = 'performance_terminal'
        verbose_name = "终端设备"
        verbose_name_plural = "终端设备"

    def __str__(self):
        return self.name


class PerformanceReport(models.Model):
    """性能测试报告模型"""
    status = models.CharField(max_length=20, choices=[
        ('0', '待执行'),
        ('1', '执行中'),
        ('2', '已完成'),
        ('3', '失败'),
        ('4', '已中断'),
    ], default='0')
    title = models.CharField(max_length=255, verbose_name="报告名称")
    error_message = models.TextField(null=True, blank=True)
    version = models.CharField(max_length=20, default='V1.0.0')  # 新增版本号字段
    result = models.CharField(max_length=50, verbose_name="执行结果")
    progress = models.IntegerField(verbose_name="进度")  # 0-100
    interrupted = models.BooleanField(default=False, verbose_name="是否中断")  # 删除此行
    remarks = models.TextField(blank=True, null=True, verbose_name="备注")
    html_content = models.TextField(blank=True, null=True, verbose_name="HTML报告内容")  # 新增字段
    file_path = models.CharField(max_length=512, blank=True, null=True)
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="创建者", null=True, blank=True)  # 允许为空
    created_at = models.DateTimeField(verbose_name="生成报告时间", auto_now_add=True)

    class Meta:
        db_table = 'performance_report'
        verbose_name = "性能测试报告"
        verbose_name_plural = "性能测试报告"


class TestExecution(models.Model):
    test = models.ForeignKey(PerformanceTest, on_delete=models.CASCADE)
    test_case = models.ForeignKey('TestCase', on_delete=models.CASCADE)
    sequence = models.IntegerField('执行顺序')
    parameters = models.JSONField('测试参数')
    status = models.CharField('状态', max_length=20, choices=PerformanceTest.STATUS_CHOICES, default='0')
    started_at = models.DateTimeField('开始时间', null=True)
    completed_at = models.DateTimeField('完成时间', null=True)
    result = models.JSONField('测试结果', null=True)


# 建议添加测试用例模板模型
class TestCaseTemplate(models.Model):
    TEST_TYPES = [
        ('optimal', '最优角度'),
        ('rvr', 'RVR衰减'),
        ('turntable', '转台测试')
    ]
    name = models.CharField(max_length=100)
    test_type = models.CharField(max_length=20, choices=TEST_TYPES)
    parameters = models.JSONField()



class Device(models.Model):
    DEVICE_TYPE_CHOICES = (
        ('turntable', '转台'),
        ('rfmatrix', 'RVR衰减器'),
    )
    device_type = models.CharField(max_length=20, choices=DEVICE_TYPE_CHOICES, unique=True)
    name = models.CharField(max_length=50)
    ip_address = models.GenericIPAddressField()
    port = models.PositiveIntegerField()
    created_by = models.ForeignKey(User, on_delete=models.CASCADE, default=1)  # 假设ID为1的用户是管理员
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_device_type_display()} - {self.name}"
