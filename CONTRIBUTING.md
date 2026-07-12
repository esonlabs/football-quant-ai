# 贡献指南

感谢你参与 Football Quant AI。提交改动前，请先搜索现有 Issue，较大的功能建议先创建 Issue 讨论范围。

## 开发流程

1. Fork 仓库并从默认分支创建功能分支。
2. 按 README 完成后端与前端安装。
3. 保持改动聚焦，并为行为变化添加或更新测试。
4. 运行后端测试、前端 lint、类型检查和构建。
5. 提交 Pull Request，说明问题、实现、验证方式和潜在风险。

## 基本原则

- 不得提交密钥、个人信息、真实用户数据、数据库、缓存或抓取日志。
- 不得伪造比赛结果、赔率、xG、伤停或阵容数据；缺失值应明确保留为空。
- 新增数据源时，必须记录来源、许可、获取方式、更新频率和已知限制。
- 新增 Provider 应放在后端 Provider/Service 层，避免在前端直接抓取第三方页面。
- 概率输出必须保留风险提示，不使用保证收益或诱导性措辞。
- Python 代码建议兼容 3.10+；前端保持 TypeScript 类型安全。

## 提交信息

推荐使用简洁的祈使句，例如：

```text
feat: add match coverage endpoint
fix: ignore wrapper models in adaptive weighting
docs: clarify data licensing boundaries
test: cover score projection ordering
```

