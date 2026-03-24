"""
embedding_providers.py
实现对各个embedding服务商的支持
"""

import asyncio
import importlib
import json
from typing import List, Optional
from urllib.parse import urlsplit, urlunsplit

import httpx
import requests

from astrbot.api import logger

TEXT = "test"


class Provider:
    def __init__(self, name: str, config: dict) -> None:
        self.name = name
        self.config = config
        self.model = config["embed_model"]
        self.batch_size = self._parse_batch_size(config.get("batch_size", 1))
        self.dim: Optional[int] = None
        self.test_embedding: Optional[List[float]] = None

    @staticmethod
    def _parse_batch_size(value) -> int:
        try:
            parsed = int(str(value).split(",")[0].strip())
            return max(parsed, 1)
        except (TypeError, ValueError):
            return 1

    def _get_embedding(self, text: str) -> Optional[list]:
        embeddings = self._get_embeddings([text])
        return embeddings[0] if embeddings else None

    def _get_embeddings(self, texts: List[str]) -> Optional[List[list]]:
        raise NotImplementedError

    async def _get_embedding_async(self, text: str) -> Optional[list]:
        embeddings = await self._get_embeddings_async([text])
        return embeddings[0] if embeddings else None

    async def _get_embeddings_async(self, texts: List[str]) -> Optional[List[list]]:
        return await asyncio.to_thread(self._get_embeddings, texts)

    def get_model_name(self) -> str:
        return self.config["embed_model"]

    def get_provider_name(self) -> str:
        return self.name

    def get_embedding(self, text: str) -> Optional[list]:
        try:
            return self._get_embedding(text)
        except requests.exceptions.Timeout:
            logger.error(f"[{self.get_provider_name()}] 请求超时")
        except requests.exceptions.ConnectionError:
            logger.error(f"[{self.get_provider_name()}] 连接错误")
        except requests.exceptions.SSLError:
            logger.error(f"[{self.get_provider_name()}] SSL证书验证失败")
        except requests.exceptions.RequestException as e:
            logger.error(f"[{self.get_provider_name()}] 请求发生异常:{str(e)}")
        except json.JSONDecodeError:
            logger.error(f"[{self.get_provider_name()}] 响应数据解析失败")
        except Exception as e:
            logger.error(f"[{self.get_provider_name()}] 未知错误: {str(e)}")
        return None

    def get_embeddings(self, texts: List[str]) -> Optional[List[list]]:
        all_embeddings = []
        try:
            for i in range(0, len(texts), self.batch_size):
                batch = texts[i : i + self.batch_size]
                response = self._get_embeddings(batch)
                if response is None:
                    raise RuntimeError("provider返回空结果")
                all_embeddings.extend(response)
            return all_embeddings
        except requests.exceptions.Timeout:
            logger.error(f"[{self.get_provider_name()}] 请求超时")
        except requests.exceptions.ConnectionError:
            logger.error(f"[{self.get_provider_name()}] 连接错误")
        except requests.exceptions.SSLError:
            logger.error(f"[{self.get_provider_name()}] SSL证书验证失败")
        except requests.exceptions.RequestException as e:
            logger.error(f"[{self.get_provider_name()}] 请求发生异常:{str(e)}")
        except json.JSONDecodeError:
            logger.error(f"[{self.get_provider_name()}] 响应数据解析失败")
        except Exception as e:
            logger.error(f"[{self.get_provider_name()}] 未知错误: {str(e)}")
        return None

    def get_dim(self) -> Optional[int]:
        if self.dim is None:
            self.is_available()
        return self.dim

    def get_test_embedding(self) -> Optional[List[float]]:
        if self.test_embedding is None:
            self.is_available()
        return self.test_embedding

    def is_available(self) -> bool:
        emb = self.get_embedding(TEXT)
        if bool(emb) and isinstance(emb, list):
            self.dim = len(emb)
            self.test_embedding = emb
            return True
        return False

    async def get_embedding_async(self, text: str) -> Optional[list]:
        try:
            return await self._get_embedding_async(text)
        except httpx.HTTPStatusError as e:
            logger.error(
                f"[{self.get_provider_name()}] API错误: {e.response.status_code} - {e.response.text}"
            )
        except httpx.RequestError as e:
            logger.error(f"[{self.get_provider_name()}] 网络请求失败: {str(e)}")
        except requests.exceptions.Timeout:
            logger.error(f"[{self.get_provider_name()}] 请求超时")
        except requests.exceptions.ConnectionError:
            logger.error(f"[{self.get_provider_name()}] 连接错误")
        except requests.exceptions.SSLError:
            logger.error(f"[{self.get_provider_name()}] SSL证书验证失败")
        except requests.exceptions.RequestException as e:
            logger.error(f"[{self.get_provider_name()}] 请求发生异常:{str(e)}")
        except json.JSONDecodeError:
            logger.error(f"[{self.get_provider_name()}] 响应数据解析失败")
        except Exception as e:
            logger.error(f"[{self.get_provider_name()}] 未知错误: {str(e)}")
        return None

    async def get_embeddings_async(self, texts: List[str]) -> Optional[List[list]]:
        all_embeddings = []
        try:
            for i in range(0, len(texts), self.batch_size):
                batch = texts[i : i + self.batch_size]
                response = await self._get_embeddings_async(batch)
                if response is None:
                    raise RuntimeError("provider返回空结果")
                all_embeddings.extend(response)
            return all_embeddings
        except httpx.HTTPStatusError as e:
            logger.error(
                f"[{self.get_provider_name()}] API错误: {e.response.status_code} - {e.response.text}"
            )
        except httpx.RequestError as e:
            logger.error(f"[{self.get_provider_name()}] 网络请求失败: {str(e)}")
        except requests.exceptions.Timeout:
            logger.error(f"[{self.get_provider_name()}] 请求超时")
        except requests.exceptions.ConnectionError:
            logger.error(f"[{self.get_provider_name()}] 连接错误")
        except requests.exceptions.SSLError:
            logger.error(f"[{self.get_provider_name()}] SSL证书验证失败")
        except requests.exceptions.RequestException as e:
            logger.error(f"[{self.get_provider_name()}] 请求发生异常:{str(e)}")
        except json.JSONDecodeError:
            logger.error(f"[{self.get_provider_name()}] 响应数据解析失败")
        except Exception as e:
            logger.error(f"[{self.get_provider_name()}] 未知错误: {str(e)}")
        return None

    async def get_dim_async(self) -> Optional[int]:
        if self.dim is None:
            await self.is_available_async()
        return self.dim

    async def get_test_embedding_async(self) -> Optional[List[float]]:
        if self.test_embedding is None:
            await self.is_available_async()
        return self.test_embedding

    async def is_available_async(self) -> bool:
        emb = await self.get_embedding_async(TEXT)
        if bool(emb) and isinstance(emb, list):
            self.dim = len(emb)
            self.test_embedding = emb
            return True
        return False


class OpenaiProvider(Provider):
    def __init__(self, name: str, config: dict) -> None:
        super().__init__(name, config)
        self.url = self._normalize_api_base(config["api_url"])
        self.api_key = self.config["api_key"]
        openai = importlib.import_module("openai")
        self.client = openai.OpenAI(api_key=self.api_key, base_url=self.url)
        self.async_client = openai.AsyncOpenAI(api_key=self.api_key, base_url=self.url)

    def _get_embeddings(self, texts: List[str]) -> Optional[List[list]]:
        response = self.client.embeddings.create(input=texts, model=self.model)
        data = self._extract_embedding_data(response)
        return [item.embedding for item in data]

    async def _get_embeddings_async(self, texts: List[str]) -> Optional[List[list]]:
        response = await self.async_client.embeddings.create(
            input=texts, model=self.model
        )
        data = self._extract_embedding_data(response)
        return [item.embedding for item in data]

    @staticmethod
    def _normalize_api_base(api_base: str | None) -> str:
        normalized = str(api_base or "").strip()
        if not normalized:
            return "https://api.openai.com/v1"

        parts = urlsplit(normalized)
        path = parts.path.rstrip("/")
        if not path:
            path = "/v1"
        return urlunsplit(parts._replace(path=path))

    def _extract_embedding_data(self, response) -> list:
        if isinstance(response, str):
            snippet = " ".join(response.strip().split())[:160]
            raise RuntimeError(
                "Embedding endpoint returned plain text/HTML instead of JSON. "
                "Please check whether api_url should end with /v1. "
                f"Response snippet: {snippet!r}"
            )

        data = getattr(response, "data", None)
        if not isinstance(data, list):
            raise RuntimeError(
                "Embedding endpoint returned an unexpected response shape. "
                "Please check whether api_url points to the OpenAI-compatible "
                "embeddings endpoint."
            )
        if not data:
            raise RuntimeError("Embedding endpoint returned an empty data list.")
        return data


class OllamaProvider(Provider):
    def __init__(self, name: str, config: dict) -> None:
        super().__init__(name, config)
        self.url = config.get("api_url", "http://localhost:11434").rstrip("/")

    def _extract_embed_response(self, data):
        if "embeddings" in data:
            return data["embeddings"]
        if "embedding" in data:
            return [data["embedding"]]
        raise RuntimeError("Ollama 响应缺少 embedding 字段")

    def _get_embedding(self, text: str) -> Optional[list]:
        results = self._get_embeddings([text])
        return results[0] if results else None

    def _get_embeddings(self, texts: List[str]) -> Optional[List[list]]:
        payload = {"model": self.model, "input": texts}
        response = requests.post(f"{self.url}/api/embed", json=payload, timeout=30)
        if response.status_code == 404:
            results = []
            for text in texts:
                legacy = requests.post(
                    f"{self.url}/api/embeddings",
                    json={"model": self.model, "prompt": text},
                    timeout=30,
                )
                legacy.raise_for_status()
                results.append(legacy.json()["embedding"])
            return results
        response.raise_for_status()
        return self._extract_embed_response(response.json())

    async def _get_embedding_async(self, text: str) -> Optional[list]:
        results = await self._get_embeddings_async([text])
        return results[0] if results else None

    async def _get_embeddings_async(self, texts: List[str]) -> Optional[List[list]]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"{self.url}/api/embed", json={"model": self.model, "input": texts}
            )
            if response.status_code == 404:
                results = []
                for text in texts:
                    legacy = await client.post(
                        f"{self.url}/api/embeddings",
                        json={"model": self.model, "prompt": text},
                    )
                    legacy.raise_for_status()
                    results.append(legacy.json()["embedding"])
                return results
            response.raise_for_status()
            return self._extract_embed_response(response.json())

    async def is_available_async(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                await client.get(f"{self.url}/api/tags")
            return await super().is_available_async()
        except httpx.RequestError:
            return False


class GeminiProvider(Provider):
    def __init__(self, name: str, config: dict) -> None:
        super().__init__(name, config)
        self.api_key = self.config["api_key"]
        genai = importlib.import_module("google.genai")
        self.client = genai.Client(api_key=self.api_key)

    def _get_embeddings(self, texts: List[str]) -> Optional[List[list]]:
        response = self.client.models.embed_content(model=self.model, contents=texts)
        return [embedding.values for embedding in response.embeddings]

    async def _get_embeddings_async(self, texts: List[str]) -> Optional[List[list]]:
        response = await self.client.aio.models.embed_content(
            model=self.model, contents=texts
        )
        return [embedding.values for embedding in response.embeddings]
