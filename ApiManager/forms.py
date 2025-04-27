from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User, TestCase, PerformanceTest

class UserLoginForm(forms.Form):
    """用户登录表单"""
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput)
    remember_me = forms.BooleanField(required=False)

class UserRegisterForm(UserCreationForm):
    """用户注册表单"""
    email = forms.EmailField(required=True)
    
    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

class TestCaseForm(forms.ModelForm):
    """测试用例基本信息表单"""
    class Meta:
        model = TestCase
        fields = ('name',)

class PerformanceTestForm(forms.ModelForm):
    """性能测试配置表单"""
    class Meta:
        model = PerformanceTest
        exclude = ('test_case',)
        widgets = {
            'forward_iperf_cmd': forms.Textarea(attrs={'rows': 2}),
            'reverse_iperf_cmd': forms.Textarea(attrs={'rows': 2}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 设置字段为非必填
        for field in self.fields:
            if field != 'condition_type':
                self.fields[field].required = False
