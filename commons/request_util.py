import json
import logging
from copy import deepcopy

import allure
import requests

from commons.config_util import get_request_config
from commons.extract_util import ExtractUtil

logger = logging.getLogger(__name__)


class RequestUtil:
    """统一请求工具。

    这个类把 requests.Session 再包了一层，主要目的是：
    1. 自动拼接 base_url。
    2. 自动合并公共参数。
    3. 自动渲染 {{变量}}。
    4. 自动打印日志、挂载 Allure 附件。
    """

    # 整个测试会话共享同一个 Session，这样登录后的 cookie 等状态可以复用。
    sess = requests.Session()

    @classmethod
    def reset_session(cls):
        cls.sess.close()
        cls.sess = requests.Session()

    def send_request(self, request_data):
        # deepcopy 是为了避免改坏原始用例数据。
        request_data = deepcopy(request_data or {})

        # 发送前先把 request_data 里的 {{token}}、{{goods_id}} 之类变量替换掉。
        request_data = ExtractUtil.render_data(request_data)

        method = str(request_data.pop("method")).upper()
        url = self._build_url(request_data.pop("url"))
        params = self._build_params(request_data.pop("params", None))

        if params:
            request_data["params"] = params

        request_config = get_request_config()
        timeout = request_config.get("timeout")
        if timeout is not None:
            # 用例里没写 timeout 时，才用全局默认值。
            request_data.setdefault("timeout", timeout)

        verify = request_config.get("verify")
        if verify is not None:
            request_data.setdefault("verify", verify)

        self._log_request(method, url, request_data)
        response = self.sess.request(method=method, url=url, **request_data)
        self._log_response(response)
        self._attach_to_allure(method, url, request_data, response)
        return response

    def send_all_request(self, **kwargs):
        return self.send_request(kwargs)

    @staticmethod
    def _build_url(url):
        # 如果 YAML 里写的是完整 URL，就直接用。
        url = str(url)
        if url.startswith(("http://", "https://")):
            return url

        # 否则自动拼接 data/config.yaml 里的 base_url。
        base_url = str(get_request_config().get("base_url", "")).rstrip("/")
        if not base_url:
            return url

        return f"{base_url}/{url.lstrip('/')}"

    @staticmethod
    def _build_params(params):
        request_config = get_request_config()

        # 先拿全局公共参数，例如 application、application_client_type。
        merged_params = deepcopy(request_config.get("public_params", {}))
        extract_data = ExtractUtil.read_all()

        # dynamic_public_params 表示“从 extract.yaml 里动态带上的公共参数”，
        # 常见场景是登录后自动把 token 放到后续请求里。
        for key in request_config.get("dynamic_public_params", []):
            value = extract_data.get(key)
            if value not in (None, ""):
                merged_params[key] = value

        # 最后再叠加当前用例自己的 params。
        if params:
            merged_params.update(params)

        return merged_params or None

    def _log_request(self, method, url, request_data):
        # safe_value 的目的是把文件对象等“不可直接序列化”的内容变成可打印形式。
        safe_data = self._safe_value(request_data)
        logger.info("Request method: %s", method)
        logger.info("Request url: %s", url)
        logger.info("Request detail: %s", json.dumps(safe_data, ensure_ascii=False, default=str))

    @staticmethod
    def _log_response(response):
        logger.info("Response status_code: %s", response.status_code)
        logger.info("Response headers: %s", dict(response.headers))
        logger.info("Response body: %s", response.text)

    def _attach_to_allure(self, method, url, request_data, response):
        # 方便在 Allure 报告里直接看到请求详情和响应详情。
        request_payload = {
            "method": method,
            "url": url,
            **self._safe_value(request_data),
        }
        allure.attach(
            json.dumps(request_payload, ensure_ascii=False, indent=2, default=str),
            name="request",
            attachment_type=allure.attachment_type.JSON,
        )

        try:
            response_body = json.dumps(response.json(), ensure_ascii=False, indent=2)
            attachment_type = allure.attachment_type.JSON
        except ValueError:
            response_body = response.text
            attachment_type = allure.attachment_type.TEXT

        allure.attach(response_body, name="response", attachment_type=attachment_type)

    def _safe_value(self, value):
        if hasattr(value, "read") and hasattr(value, "name"):
            # 如果请求里带了文件上传，日志里只记录文件名，避免直接打印二进制内容。
            return {"file": getattr(value, "name", "unknown")}

        if isinstance(value, dict):
            return {key: self._safe_value(item) for key, item in value.items()}

        if isinstance(value, list):
            return [self._safe_value(item) for item in value]

        if isinstance(value, tuple):
            return tuple(self._safe_value(item) for item in value)

        return value
