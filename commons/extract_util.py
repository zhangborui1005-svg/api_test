import json
import logging
import re

import jsonpath

from commons.config_util import get_extract_file
from commons.yaml_util import YamlUtil

logger = logging.getLogger(__name__)
# 用 {{变量名}} 这种形式做参数关联，例如 "{{token}}"、"订单号={{order_id}}"。
PLACEHOLDER_PATTERN = re.compile(r"\{\{\s*(.*?)\s*\}\}")


class ExtractUtil:
    """接口关联工具类。

    这个类承担两件非常重要的事：
    1. 从响应里提取值，保存到 extract.yaml。
    2. 在后续请求/断言/SQL 中，把 {{变量}} 渲染成真实值。
    """

    @classmethod
    def _yaml_util(cls):
        return YamlUtil(get_extract_file())

    @classmethod
    def read_all(cls):
        data = cls._yaml_util().read() or {}
        if not isinstance(data, dict):
            raise TypeError("extract.yaml must contain a dict structure.")
        return data

    @classmethod
    def clear(cls):
        cls._yaml_util().write({})
        logger.info("Cleared extract variables.")

    @classmethod
    def save_values(cls, mapping):
        if not mapping:
            return {}

        data = cls.read_all()
        data.update(mapping)
        cls._yaml_util().write(data)
        logger.info("Saved extract variables: %s", mapping)
        return mapping

    @classmethod
    def get_value(cls, key, default=None):
        return cls.read_all().get(key, default)

    @classmethod
    def render_data(cls, data):
        # 对任意嵌套数据做变量替换，支持 dict/list/tuple/str。
        variables = cls.read_all()
        return cls._render_value(data, variables)

    @classmethod
    def _render_value(cls, data, variables):
        if isinstance(data, dict):
            return {key: cls._render_value(value, variables) for key, value in data.items()}

        if isinstance(data, list):
            return [cls._render_value(item, variables) for item in data]

        if isinstance(data, tuple):
            return tuple(cls._render_value(item, variables) for item in data)

        if not isinstance(data, str):
            return data

        full_match = PLACEHOLDER_PATTERN.fullmatch(data)
        if full_match:
            # 如果整个字符串就是一个占位符，尽量保留原始类型。
            # 例如 "{{order_id}}" 渲染后仍然可以是 int，而不是字符串 "123"。
            return cls._lookup_variable(full_match.group(1), variables)

        return PLACEHOLDER_PATTERN.sub(
            # 如果占位符只是字符串的一部分，那就只能按字符串拼接。
            lambda match: str(cls._lookup_variable(match.group(1), variables)),
            data,
        )

    @staticmethod
    def _lookup_variable(name, variables):
        key = name.strip()
        if key not in variables:
            raise KeyError(f"Extract variable '{key}' was not found in extract.yaml.")
        return variables[key]

    @classmethod
    def extract_from_response(cls, response, rules):
        # rules 来自 YAML 里的 extract 配置，格式通常是：
        # extract:
        #   token:
        #     jsonpath: $.data.token
        if not rules:
            return {}

        extracted = {}
        for variable_name, rule in rules.items():
            extracted[variable_name] = cls._extract_value(response, rule)

        cls.save_values(extracted)
        return extracted

    @classmethod
    def _extract_value(cls, response, rule):
        if not isinstance(rule, dict):
            raise TypeError("Each extract rule must be a dict.")

        if "jsonpath" in rule:
            # jsonpath 适合从 JSON 响应中按路径取值。
            data = response.json()
            result = jsonpath.jsonpath(data, rule["jsonpath"])
            if result in (False, None, []):
                raise AssertionError(f"jsonpath extract failed: {rule['jsonpath']}")
            return result[0] if len(result) == 1 else result

        if "regex" in rule:
            # regex 适合从 text/header/cookie/url 里按正则抓值。
            source_text = cls._get_source_text(response, rule.get("source", "text"))
            match = re.search(rule["regex"], source_text)
            if not match:
                raise AssertionError(f"regex extract failed: {rule['regex']}")
            return match.group(rule.get("group", 1))

        raise KeyError("Extract rule must define either 'jsonpath' or 'regex'.")

    @staticmethod
    def _get_source_text(response, source):
        if source == "text":
            return response.text
        if source == "headers":
            return json.dumps(dict(response.headers), ensure_ascii=False)
        if source == "cookies":
            return json.dumps(response.cookies.get_dict(), ensure_ascii=False)
        if source == "url":
            return response.url
        raise ValueError(f"Unsupported regex source: {source}")
