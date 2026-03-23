from typing import List, Optional
import asyncio
import time

from astrbot.api import logger

from .utils import vec_similarity
from .embedding_providers import Provider


class ModelGroupProvider:
    """聚合所有 test_embedding 一致的 provider，暴露 EmbeddingAdapter 所有接口"""

    def __init__(self, name: str, providers: List[Provider], default_provider_index: int = 0):
        self.name = name
        if not providers:
            raise ValueError("ModelGroupProvider初始化时providers不能为空")
        self.providers = providers
        self.test_embedding = providers[0].get_test_embedding()
        self._embedding_cache = {}

        self._cache_expire = 20
        self.epsilon = 1e-6
        self.default_provider_index = default_provider_index
        self.balance_threshold = 10
        self.batch_size = 8

    def add_provider(self, provider: Provider):
        if not hasattr(provider, "get_test_embedding"):
            raise ValueError("provider必须实现get_test_embedding方法")
        try:
            similarity = vec_similarity(self.test_embedding, provider.get_test_embedding())
            logger.info(f"添加provider: {provider.get_provider_name()}到{self.name}，相似度为{similarity}")
            if similarity > 1 - self.epsilon:
                self.providers.append(provider)
                return True
            return False
        except Exception:
            return False

    def set_default_provider(self, index: int):
        if index < 0 or index >= len(self.providers):
            raise ValueError("provider索引越界")
        self.default_provider_index = index

    def _get_from_cache(self, text: str):
        item = self._embedding_cache.get(text)
        if item is None:
            return None
        return item[1]

    def _set_cache(self, text: str, value):
        if value is not None:
            self._embedding_cache[text] = (time.time(), value)

    def _cleanup_cache(self):
        now = time.time()
        expired = [k for k, (ts, _) in self._embedding_cache.items() if now - ts >= self._cache_expire]
        for key in expired:
            del self._embedding_cache[key]

    def _validate_batch_result(self, texts: List[str], results):
        if results is None:
            raise RuntimeError("provider返回空结果")
        if len(results) != len(texts):
            raise RuntimeError(f"provider返回数量异常，期望 {len(texts)} 条，实际 {len(results)} 条")
        return results

    def _provider_order(self, preferred_index: Optional[int] = None):
        if preferred_index is None:
            preferred_index = self.default_provider_index
        return [preferred_index] + [i for i in range(len(self.providers)) if i != preferred_index]

    def _remember_success(self, provider_index: int):
        self.default_provider_index = provider_index

    def _run_single_with_fallback(self, text: str, preferred_index: Optional[int] = None):
        last_error = None
        for provider_index in self._provider_order(preferred_index):
            provider = self.providers[provider_index]
            try:
                result = provider.get_embedding(text)
                if result is None:
                    raise RuntimeError("provider返回空结果")
                self._remember_success(provider_index)
                return result
            except Exception as e:
                last_error = e
                logger.error(f"provider {provider.get_provider_name()} 处理文本失败，尝试下一个provider: {str(e)}")
        raise RuntimeError(f"所有provider均处理失败: {str(last_error)}")

    def _run_batch_with_fallback(self, batch: List[str], preferred_index: Optional[int] = None):
        last_error = None
        for provider_index in self._provider_order(preferred_index):
            provider = self.providers[provider_index]
            try:
                results = provider.get_embeddings(batch)
                results = self._validate_batch_result(batch, results)
                self._remember_success(provider_index)
                return results
            except Exception as e:
                last_error = e
                logger.error(f"provider {provider.get_provider_name()} 批量处理失败，尝试下一个provider: {str(e)}")
        raise RuntimeError(f"所有provider均处理失败: {str(last_error)}")

    def get_embedding(self, text: str):
        self._cleanup_cache()
        cached = self._get_from_cache(text)
        if cached is not None:
            return cached
        result = self._run_single_with_fallback(text)
        self._set_cache(text, result)
        return result

    def get_embeddings(self, texts: List[str]):
        self._cleanup_cache()
        unique_texts = list(dict.fromkeys(texts))
        cache_map = {}
        uncached_texts = []
        for text in unique_texts:
            cached = self._get_from_cache(text)
            if cached is not None:
                cache_map[text] = cached
            else:
                uncached_texts.append(text)
        if uncached_texts:
            results = self._run_batch_with_fallback(uncached_texts)
            for text, result in zip(uncached_texts, results):
                self._set_cache(text, result)
                cache_map[text] = result
        return [cache_map[text] for text in texts]

    def get_dim(self):
        for provider_index in self._provider_order():
            dim = self.providers[provider_index].get_dim()
            if dim is not None:
                self._remember_success(provider_index)
                return dim
        raise RuntimeError("当前模型组没有可用的维度信息")

    def get_model_name(self):
        return self.name

    def get_provider_name(self):
        return self.providers[self.default_provider_index].get_provider_name()

    def is_available(self):
        return any(p.is_available() for p in self.providers)

    async def get_embedding_async(self, text: str):
        self._cleanup_cache()
        cached = self._get_from_cache(text)
        if cached is not None:
            return cached
        result = await self._run_single_with_fallback_async(text)
        self._set_cache(text, result)
        return result

    async def _run_single_with_fallback_async(self, text: str, preferred_index: Optional[int] = None):
        last_error = None
        for provider_index in self._provider_order(preferred_index):
            provider = self.providers[provider_index]
            try:
                result = await provider.get_embedding_async(text)
                if result is None:
                    raise RuntimeError("provider返回空结果")
                self._remember_success(provider_index)
                return result
            except Exception as e:
                last_error = e
                logger.error(f"provider {provider.get_provider_name()} 处理文本失败，尝试下一个provider: {str(e)}")
        raise RuntimeError(f"所有provider均处理失败: {str(last_error)}")

    async def _run_batch_with_fallback_async(self, batch: List[str], preferred_index: int):
        last_error = None
        for provider_index in self._provider_order(preferred_index):
            provider = self.providers[provider_index]
            try:
                results = await provider.get_embeddings_async(batch)
                results = self._validate_batch_result(batch, results)
                self._remember_success(provider_index)
                return results
            except Exception as e:
                last_error = e
                logger.error(f"provider {provider.get_provider_name()} 处理文本失败，尝试下一个provider: {str(e)}")
        raise RuntimeError(f"所有provider均处理失败: {str(last_error)}")

    async def get_embeddings_async(self, texts: List[str]):
        self._cleanup_cache()
        unique_texts = list(dict.fromkeys(texts))
        cache_map = {}
        uncached_texts = []
        for text in unique_texts:
            cached = self._get_from_cache(text)
            if cached is not None:
                cache_map[text] = cached
            else:
                uncached_texts.append(text)

        if uncached_texts:
            if len(uncached_texts) < self.balance_threshold or len(self.providers) == 1:
                results = await self._run_batch_with_fallback_async(uncached_texts, self.default_provider_index)
                for text, result in zip(uncached_texts, results):
                    self._set_cache(text, result)
                    cache_map[text] = result
            else:
                batches = [uncached_texts[i:i + self.batch_size] for i in range(0, len(uncached_texts), self.batch_size)]
                tasks = []
                for i, batch in enumerate(batches):
                    preferred_index = i % len(self.providers)
                    tasks.append(asyncio.create_task(self._run_batch_with_fallback_async(batch, preferred_index)))
                finished = await asyncio.gather(*tasks)
                for batch, results in zip(batches, finished):
                    for text, result in zip(batch, results):
                        self._set_cache(text, result)
                        cache_map[text] = result

        return [cache_map[text] for text in texts]

    async def get_dim_async(self):
        for provider_index in self._provider_order():
            dim = await self.providers[provider_index].get_dim_async()
            if dim is not None:
                self._remember_success(provider_index)
                return dim
        raise RuntimeError("当前模型组没有可用的维度信息")

    async def is_available_async(self):
        results = await asyncio.gather(*[p.is_available_async() for p in self.providers], return_exceptions=True)
        return any((not isinstance(item, Exception) and bool(item)) for item in results)
