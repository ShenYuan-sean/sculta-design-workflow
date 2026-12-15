# 安装板修改约定

- 先读 README.md。以 bracket.sculta 的七个尺寸参数为准，单位为 mm，使用独立的正十进制数值。保留底面 Z = 0 和 XY 中心基准，除非任务明确要求改变。
- 改动孔距或孔径后，计算孔间与孔到板边的最小净距。保留示例的 3 mm 约束。涉及孔数或外形变化时，同步说明设计意图并更新 verify.py 的几何预期。
- 从工作流根目录运行 `python workflow.py check demo` 和 `python workflow.py build demo`。记录改动前后的尺寸、最小净距和校验结果。在 README.md 维护当前基准和变更原因。
- 只提交源文件、说明和校验逻辑。STEP 与预览图都由构建生成。
