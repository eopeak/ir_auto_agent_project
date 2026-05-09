# 红外测温相机自动化适配 Agent 系统

这是一个**可运行的完整项目模板**，用于演示“新型号红外测温摄像头接入 → 自动测试 → 数据采集 → 温度补偿模型拟合 → 标定文档生成 → C++/Python 驱动参数更新”的端到端流程。

> 当前版本内置 `MockCamera`、`MockBlackbody`、`MockMotionStage`，可以在没有真实硬件的情况下跑通全流程。接入真实设备时，只需要替换 `src/ir_auto_agent/hardware/` 下的接口实现。

## 1. 项目结构

```text
ir_auto_agent_project/
├── configs/
│   └── settings.yaml                  # 测试温度、距离、阈值、路径配置
├── drivers/
│   ├── cpp_driver/
│   │   └── camera_calibration_registry.cpp
│   └── python_driver/
│       └── camera_calibration_registry.py
├── src/ir_auto_agent/
│   ├── main.py                        # CLI 入口
│   ├── orchestrator.py                # 多 Agent 流程编排
│   ├── agents/
│   │   ├── test_agent.py              # 型号识别、测试用例生成、闭环验证
│   │   ├── acquisition_agent.py       # VLA 采集控制、数据有效性判断、采样策略调整
│   │   ├── fitting_agent.py           # 温度模型拟合、误差统计、文档生成
│   │   ├── review_agent.py            # 阈值审核门禁
│   │   └── code_update_agent.py       # 自动写入 C++/Python 驱动参数
│   ├── hardware/
│   │   ├── interfaces.py              # 相机、黑体、位移平台抽象接口
│   │   └── mock_devices.py            # Mock 硬件实现
│   ├── models/
│   │   └── temperature_model.py       # Transformer 可插拔模型 + 稳定回退拟合器
│   ├── schemas.py                     # 数据结构
│   └── utils/
│       ├── io.py
│       └── logging.py
├── tests/
│   └── test_demo_pipeline.py
├── run_demo.py
└── requirements.txt
```

## 2. 快速运行

```bash
cd ir_auto_agent_project
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
python run_demo.py
```

运行后会生成：

```text
outputs/
├── raw_samples/*.csv                  # 原始采样数据
├── calibration/*.json                 # 标定参数
├── reports/*.md                       # 结构化标定报告
└── commits/*.md                       # 模拟提交记录
```

同时会自动修改：

```text
drivers/cpp_driver/camera_calibration_registry.cpp
drivers/python_driver/camera_calibration_registry.py
```

## 3. 接入真实设备的方法

实现以下三个接口即可：

- `CameraInterface`
- `BlackbodyInterface`
- `MotionStageInterface`

接口位置：

```text
src/ir_auto_agent/hardware/interfaces.py
```

例如，把真实相机 SDK 的读取逻辑写入：

```python
class RealCamera(CameraInterface):
    def get_hardware_id(self) -> str:
        return sdk.read_hardware_id()

    def capture_radiometric_frame(self) -> np.ndarray:
        return sdk.get_radiometric_frame()
```

然后在 `hardware/factory.py` 或 `orchestrator.py` 中替换 Mock 设备。

## 4. 与 Claude Code 的关系

本项目中的 `CodeUpdateAgent` 默认使用确定性规则修改 C++/Python 驱动，避免不可控改写。若环境中安装了 `claude` CLI，可以在 `configs/settings.yaml` 中启用：

```yaml
code_update:
  use_claude_code: true
```

实际工程中推荐策略：

1. Agent 生成结构化参数 JSON；
2. 确定性 patcher 负责写入已知配置结构体；
3. Claude Code 只用于生成辅助说明、单元测试、迁移脚本或复杂代码定位；
4. 所有修改都必须经过测试与人工审核门禁。

## 5. 注意事项

该项目是工程化参考实现，不包含厂商私有 SDK、真实黑体串口协议、机械臂/滑台控制协议。真实部署时必须补齐硬件适配层，并根据你的测温精度指标重新设置阈值。
