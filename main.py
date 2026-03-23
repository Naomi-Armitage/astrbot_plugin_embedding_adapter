"""
main.py
插件主程序
"""

import asyncio
from typing import List, Optional

from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.api import logger

from .provider_mapping import get_provider, PROVIDER_CLASS_MAP, has_meaningful_config
from .model_group import ModelGroupProvider


@register("astrbot_plugin_embedding_adapter", "AnYan", "提供对各种服务商的embedding模型支持", "1.2.4")
class EmbeddingAdapter(Star):
    def __init__(self, context: Context, config: dict):
        super().__init__(context)
        self.config = config
        self.providers = {}
        self.groups = {}
        self.unable_groups = []
        self.current_provider_group: Optional[ModelGroupProvider] = None

        for api_name in PROVIDER_CLASS_MAP:
            if api_name not in config:
                continue
            provider_config = config.get(api_name) or {}
            if not isinstance(provider_config, dict):
                logger.warning(f"跳过服务商 {api_name}: 配置格式不是对象")
                continue

            if api_name == "openai":
                self._init_openai_providers(provider_config)
            else:
                if not has_meaningful_config(api_name, provider_config):
                    logger.info(f"跳过服务商 {api_name}: 未提供完整配置")
                    continue
                self._provider_init(api_name, api_name, provider_config)

        self._build_groups()
        self._restore_or_select_default_group()

    def _save_config(self):
        save_func = getattr(self.config, "save_config", None)
        if callable(save_func):
            save_func()

    def _init_openai_providers(self, provider_config: dict):
        api_urls = [u.strip() for u in str(provider_config.get("api_url", "")).split(",") if u.strip()]
        api_keys = [k.strip() for k in str(provider_config.get("api_key", "")).split(",") if k.strip()]
        embed_models = [m.strip() for m in str(provider_config.get("embed_model", "")).split(",") if m.strip()]
        batch_sizes = [b.strip() for b in str(provider_config.get("batch_size", "1")).split(",") if b.strip()]

        total = min(len(api_urls), len(api_keys), len(embed_models))
        if total == 0:
            logger.info("跳过服务商 openai: 未提供完整的 api_url/api_key/embed_model 组合")
            return

        for idx in range(total):
            multi_provider_config = {
                "api_url": api_urls[idx],
                "api_key": api_keys[idx],
                "embed_model": embed_models[idx],
                "batch_size": batch_sizes[idx] if idx < len(batch_sizes) else "1",
            }
            provider_name = f"openai_{idx + 1}" if total > 1 else "openai"
            self._provider_init("openai", provider_name, multi_provider_config)

    def _provider_init(self, api_name: str, group_name: str, provider_config: dict):
        try:
            provider = get_provider(api_name, group_name, provider_config)
            self.providers[group_name] = provider
            logger.info(f"成功初始化服务商: {group_name}")
            return provider
        except ValueError as e:
            logger.error(f"服务商 {group_name} 初始化失败: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"服务商 {group_name} 初始化失败: {str(e)}")
            return None

    def _build_groups(self):
        for provider_name, provider in self.providers.items():
            if provider is None:
                continue
            if provider.is_available():
                has_group = False
                for _, group in self.groups.items():
                    if group.add_provider(provider):
                        has_group = True
                        break

                if not has_group:
                    group_name = provider.get_model_name()
                    self.groups[group_name] = ModelGroupProvider(group_name, [provider])
                    logger.info(f"成功创建新的模型组: {group_name}")
            else:
                self.unable_groups.append(provider_name)

    def _coerce_index(self, value, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _restore_or_select_default_group(self):
        if not self.groups:
            return

        whichgroup = self.config.get("whichgroup")
        provider_index = self._coerce_index(self.config.get("whichproviderindex"), 0)

        if whichgroup and whichgroup in self.groups:
            group = self.groups[whichgroup]
            try:
                group.set_default_provider(provider_index)
            except ValueError:
                logger.warning(f"配置的 whichproviderindex={provider_index} 越界，回退为 0")
                group.set_default_provider(0)
            self.current_provider_group = group
            return

        first_group_name = next(iter(self.groups))
        self.current_provider_group = self.groups[first_group_name]
        self.config["whichgroup"] = first_group_name
        self.config["whichproviderindex"] = self.current_provider_group.default_provider_index
        self._save_config()
        logger.info(f"未指定 whichgroup，自动选择第一个可用模型组: {first_group_name}")

    def _require_current_group(self) -> ModelGroupProvider:
        if self.current_provider_group is None:
            raise ValueError("当前没有可用的embedding服务商，请检查插件配置")
        return self.current_provider_group

    def get_embedding(self, text: str):
        return self._require_current_group().get_embedding(text)

    def get_embeddings(self, texts: List[str]):
        return self._require_current_group().get_embeddings(texts)

    def get_dim(self):
        return self._require_current_group().get_dim()

    def get_model_name(self):
        return self._require_current_group().get_model_name()

    def get_provider_name(self):
        return self._require_current_group().get_provider_name()

    def is_available(self):
        return self._require_current_group().is_available()

    async def get_embedding_async(self, text: str):
        return await self._require_current_group().get_embedding_async(text)

    async def get_embeddings_async(self, texts: List[str]):
        return await self._require_current_group().get_embeddings_async(texts)

    async def get_dim_async(self):
        return await self._require_current_group().get_dim_async()

    async def is_available_async(self):
        return await self._require_current_group().is_available_async()

    @filter.command_group("Embedding_Manager", alias={"em"})
    def embedding_manager(self):
        pass

    @filter.permission_type(filter.PermissionType.ADMIN)
    @embedding_manager.command("list", alias={"ls"})
    async def list_groupgroups(self, event: AstrMessageEvent):
        if not self.groups:
            yield event.plain_result("未配置任何有效的embedding服务商")
            return

        reply_list = []
        for group_name, group in self.groups.items():
            current_flag = "[√]" if group == self.current_provider_group else "[  ]"
            reply_list.append(f"{current_flag} {group_name}:")
            results = await asyncio.gather(
                *[provider.is_available_async() for provider in group.providers],
                return_exceptions=True,
            )
            for i, (provider, available) in enumerate(zip(group.providers, results)):
                is_available = not isinstance(available, Exception) and bool(available)
                current_flag2 = "[√]" if i == group.default_provider_index else "[  ]"
                reply_list.append(
                    f"\t({i}) {current_flag2} {provider.get_provider_name()} {'(可用)' if is_available else '(不可用)'}"
                )

        if self.unable_groups:
            reply_list.append("不可用的服务商:")
            for provider_name in self.unable_groups:
                reply_list.append(f"\t{provider_name}")

        yield event.plain_result("\n".join(reply_list))

    @filter.permission_type(filter.PermissionType.ADMIN)
    @embedding_manager.command("select")
    async def select_group(self, event: AstrMessageEvent, name: str, default_index: int = 0):
        if name not in self.groups:
            yield event.plain_result(f"切换失败，不存在服务商：{name}")
            return

        try:
            selected_index = int(default_index)
        except (TypeError, ValueError):
            yield event.plain_result(f"切换失败，提供商索引必须是整数：{default_index}")
            return

        group = self.groups[name]
        try:
            group.set_default_provider(selected_index)
        except ValueError as e:
            yield event.plain_result(f"切换失败，提供商索引越界: {str(e)}")
            return

        self.current_provider_group = group
        self.config["whichgroup"] = name
        self.config["whichproviderindex"] = selected_index
        self._save_config()
        yield event.plain_result(
            f"已切换到模型为{name}的服务商：{group.providers[selected_index].get_provider_name()}"
        )

    async def terminate(self):
        pass
