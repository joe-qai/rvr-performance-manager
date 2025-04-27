from django.contrib import admin
from .models import (
    User, 
    TestCase, 
    PerformanceTest  # 确保这个模型已定义
)

# 注册模型到管理后台
# 修改User导入方式
from django.contrib.auth import get_user_model
User = get_user_model()

@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'is_staff', 'is_active')
    search_fields = ('username', 'email')
    list_filter = ('is_staff', 'is_active')

@admin.register(TestCase)
class TestCaseAdmin(admin.ModelAdmin):
    list_display = ('name', 'test_type', 'created_by', 'created_at')
    list_filter = ('test_type', 'created_by')
    search_fields = ('name',)

@admin.register(PerformanceTest)
class PerformanceTestAdmin(admin.ModelAdmin):
    # 修改为模型中实际存在的字段
    list_display = ('id', 'get_name', 'get_created_by', 'get_created_at', 'get_status')
    list_filter = ('id',)  # 使用确定存在的字段
    search_fields = ('id',)  # 使用确定存在的字段
    
    def get_name(self, obj):
        return str(obj)
    get_name.short_description = '名称'
    
    def get_created_by(self, obj):
        return str(obj.created_by) if hasattr(obj, 'created_by') else '-'
    get_created_by.short_description = '创建者'
    
    def get_created_at(self, obj):
        return obj.created_at if hasattr(obj, 'created_at') else '-'
    get_created_at.short_description = '创建时间'
    
    def get_status(self, obj):
        return obj.status if hasattr(obj, 'status') else '-'
    get_status.short_description = '状态'
