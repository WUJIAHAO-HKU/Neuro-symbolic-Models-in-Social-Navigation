# 开源与附录发布计划

## 1. 代码仓库结构
- `main` 分支：稳定版本，对应论文提交
- `dev` 分支：持续开发，含最新实验脚本
- 标签：`v1.0-preprint`、`v1.0-camera-ready`

## 2. 发布内容
1. **源代码**：含感知、接地、推理、规则学习、规划与Gazebo场景
2. **数据包**：
   - 仿真轨迹（JSON/ROS bag 摘要）
   - 真实机器人日志（匿名化、含伦理声明）
3. **模型权重**：
   - 感知网络 (ONNX)
   - 强化学习策略 (PyTorch)
4. **可复现实验脚本**：`scripts/run_suite.sh`、`notebooks/analysis.ipynb`
5. **文档**：API 说明、实验教程、伦理与隐私声明

## 3. 发布流程
1. 清理仓库、添加 LICENSE（推介 Apache-2.0）
2. 使用 Git LFS 管理 >100MB 文件
3. 在 GitHub + Gitee 同步镜像
4. 发布 Release 附件：数据、模型、Docker 镜像
5. 在论文附录提供 DOI（Zenodo/figshare）

## 4. 附录材料
- **A. 方法推导**：符号接地学习、心理状态更新、HRL伪代码
- **B. 额外实验**：多密度行人、障碍物变化
- **C. 用户研究细节**：问卷、统计分析脚本
- **D. 安全与伦理**：志愿者协议、风险评估

## 5. 维护计划
- Issue 模板：Bug、Feature、Question
- 每季度整理里程碑，发布维护日志
- 建立贡献指南 (CONTRIBUTING.md)，列出开发规范与测试要求
