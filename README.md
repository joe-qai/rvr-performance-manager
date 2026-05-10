# RVR性能测试管理平台

RVR性能测试管理平台是一个基于Django的自动化测试系统，用于对WiFi设备进行RvR（Receive vs Receive）性能测试。该平台支持单角度和全角度测试模式，自动生成包含图表的Excel报告。

## 功能特性

- **用户管理**: 支持用户注册、登录、登出功能
- **测试用例管理**: 创建、编辑、删除测试用例，支持单角度和全角度两种测试类型
- **终端设备管理**: 管理测试终端设备信息
- **性能测试执行**: 支持异步执行性能测试，实时显示进度
- **报告生成**: 自动生成Excel报告，包含测试数据和图表
- **设备管理**: 管理转台和RVR衰减器设备配置
- **iperf3服务器管理**: 控制iperf3测试服务器的启动和停止
- **Swagger文档**: 提供完整的API接口文档

## 技术栈

- **框架**: Django 4.2.14
- **数据库**: SQLite
- **API框架**: Django REST Framework
- **API文档**: drf-yasg (Swagger/OpenAPI)
- **数据处理**: pandas 2.0.3
- **Excel处理**: openpyxl 3.1.4
- **串口通信**: pyserial 3.5
- **图表生成**: matplotlib 3.7.2
- **实时通信**: Django Channels 4.1.0

## 项目结构

```
RVR_performance_swagger/
├── ApiManager/                 # 核心应用模块
│   ├── utils/                  # 工具类
│   │   ├── DeviceControllerBase.py   # 设备控制器基类
│   │   ├── RFMatrix.py               # RVR衰减器控制器
│   │   ├── Turntable.py              # 转台控制器
│   │   ├── SerialDevice.py           # 串口设备通信
│   │   ├── router_device.py          # 路由器设备控制
│   │   ├── iperf3_server.py          # iperf3服务器管理
│   │   ├── log_console.py            # 日志控制台
│   │   ├── common.py                 # 通用工具函数
│   │   └── generate_report.py        # 报告生成
│   ├── migrations/             # 数据库迁移文件
│   ├── __init__.py
│   ├── admin.py                # Django Admin配置
│   ├── api_views.py            # API视图
│   ├── apps.py                 # 应用配置
│   ├── forms.py                # 表单定义
│   ├── generate_testcase.py    # 测试用例生成
│   ├── models.py               # 数据模型
│   ├── tasks.py                # 异步任务
│   ├── test_runners.py         # 测试执行器
│   ├── urls.py                 # 路由配置
│   └── views.py                # 网页视图
├── RVRPerformanceManager/      # 项目配置
│   ├── __init__.py
│   ├── asgi.py                 # ASGI配置
│   ├── jinja2_env.py           # Jinja2模板配置
│   ├── settings.py             # 项目设置
│   ├── urls.py                 # 根路由配置
│   └── wsgi.py                 # WSGI配置
├── iperf3_Server/              # iperf3服务器程序
├── logs/                       # 日志目录
├── staticfiles/                # 静态文件
├── db.sqlite3                  # SQLite数据库
├── manage.py                   # Django管理脚本
└── requirements.txt            # 依赖列表
```

## 快速开始

### 环境要求

- Python 3.9+
- pip

### 安装步骤

1. **克隆项目**
   ```bash
   git clone <repository-url>
   cd RVR_performance_swagger
   ```

2. **安装依赖**
   ```bash
   pip install -r requirements.txt
   ```

3. **数据库迁移**
   ```bash
   python manage.py migrate
   ```

4. **创建超级用户**
   ```bash
   python manage.py createsuperuser
   ```

5. **启动开发服务器**
   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```

6. **访问应用**
   
   打开浏览器访问: http://localhost:8000
   
   **Swagger 接口文档:**
   
   | 文档类型 | 访问地址 |
   |---------|---------|
   | Swagger UI | http://localhost:8000/swagger/ |
   | Redoc | http://localhost:8000/redoc/ |
   | JSON 格式 | http://localhost:8000/swagger.json |
   | YAML 格式 | http://localhost:8000/swagger.yaml |

## API接口

### 用户认证

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/login/` | POST | 用户登录 |
| `/api/register/` | POST | 用户注册 |
| `/api/logout/` | POST | 用户登出 |

### 测试用例管理

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/case/list/` | GET | 获取测试用例列表 |
| `/api/case/add/` | POST | 添加测试用例 |
| `/api/get_case/<id>/` | GET | 获取测试用例详情 |
| `/api/edit_case/<id>/` | POST | 编辑测试用例 |
| `/api/delete_case/<id>/` | POST | 删除测试用例 |

### 终端管理

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/terminals/list` | GET | 获取终端列表 |
| `/api/terminals/add/` | POST | 添加终端 |
| `/api/terminals/<id>/` | GET/POST | 获取/编辑终端 |
| `/api/terminals/<id>/delete/` | POST | 删除终端 |

### 性能测试

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/add_performance_test/` | POST | 创建性能测试 |
| `/api/performance/reports/list` | GET | 获取报告列表 |
| `/api/performance/reports/<id>/download/` | GET | 下载报告 |
| `/api/performance/reports/<id>/delete/` | POST | 删除报告 |

### 设备管理

| 接口 | 方法 | 描述 |
|------|------|------|
| `/api/devices/list/` | GET | 获取设备列表 |
| `/api/devices/add/` | POST | 添加设备 |
| `/api/devices/<id>/edit/` | POST | 编辑设备 |
| `/api/devices/<id>/delete/` | POST | 删除设备 |

## 测试类型

### 单角度RvR测试

在指定角度下，通过改变RVR衰减值测试WiFi性能：

- 设置固定角度（支持2.4G/5.2G/5.8G频段最优角度）
- 配置RVR衰减范围和步长
- 分别测试Tx和Rx方向

### 全角度测试

在多个角度下进行RVR性能测试：

- 配置角度范围和步长
- 支持特测衰减点配置
- 生成雷达图展示各角度性能

## 设备配置

系统支持以下设备的控制：

- **转台**: 控制天线角度
- **RVR衰减器**: 控制信号衰减
- **路由器**: 修改WiFi信道
- **终端串口**: 发送iperf命令并接收结果

## 报告生成

测试完成后自动生成Excel报告，包含：

- 测试数据表格
- Bitrate vs RVR折线图（单角度测试）
- Bitrate vs Angle雷达图（全角度测试）
- 支持Tx和Rx方向数据对比

## 日志管理

系统提供日志查看功能：

- 应用日志: `logs/rvr_app.log`
- iperf服务器日志: `logs/iperf_server.log`

## 配置说明

主要配置项位于 `RVRPerformanceManager/settings.py`：

```python
# 设备配置
DEVICE_CONFIG = {
    'turntable': {
        'ip': '192.168.1.101',
        'port': 4001
    },
    'rfmatrix': {
        'ip': '192.168.1.88', 
        'port': 4001
    }
}

# 邮件配置（用于密码重置）
EMAIL_HOST = 'smtp.feishu.cn'
EMAIL_PORT = 465
```

## 注意事项

1. 确保测试环境中已正确连接转台、RVR衰减器等硬件设备
2. iperf3服务器程序位于 `iperf3_Server/` 目录
3. 测试执行前请确保串口设备已正确连接
4. 建议在测试前启动iperf3服务器

## 许可证

BSD License