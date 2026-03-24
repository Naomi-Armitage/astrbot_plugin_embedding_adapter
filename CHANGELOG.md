# Changelog

## Fork Maintenance - 2026-03-24

- 将 `metadata.yaml` 中的版本号同步回官方 `master` 当前版本 `v1.1.0`。
- 新增独立的 `CHANGELOG.md`，方便后续持续记录 fork 侧维护变更。
- 记录当前 fork 相比官方实现的主要差异，便于后续对照和继续整理。
- 当前 fork 文档与实现以 Gemini 作为已支持的平台之一。
- Provider 初始化阶段对空配置和不完整配置做了更稳妥的跳过处理。
- 模型组选择、Provider 回退、缓存复用和异步批处理逻辑都较官方实现有额外调整。

## v1.1.0

- 支持按模型聚合同类 API，并允许同一模型配置多个 Provider。
- `get_embeddings_async` 在配置多个模型端点时支持分摊批量请求。
- 增加 embedding 缓存，减少重复文本带来的重复请求。
