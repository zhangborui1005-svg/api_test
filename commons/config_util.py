"""项目配置工具。

这个文件专门负责两类事情：
1. 统一管理项目里的常用路径。
2. 从 data/config.yaml 里读取配置，并提供不同模块需要的配置片段。
"""

from functools import lru_cache
from pathlib import Path

from commons.yaml_util import YamlUtil

# 项目根目录和几个常用目录，其他模块都从这里拿路径，避免到处手写路径字符串。
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
LOG_DIR = ROOT_DIR / "logs"
REPORT_DIR = ROOT_DIR / "reports"
TEMP_DIR = ROOT_DIR / "temps"


@lru_cache
def get_config():
    # lru_cache 的作用：配置文件读取一次后缓存起来，避免反复读磁盘。
    return YamlUtil(DATA_DIR / "config.yaml").read() or {}


def reload_config():
    # 当你修改了 config.yaml，想在运行中重新读取时，可以调用这个函数。
    get_config.cache_clear()
    return get_config()


def get_project_config():
    return get_config().get("project", {})


def get_request_config():
    return get_config().get("request", {})


def get_mysql_config():
    return get_config().get("mysql", {})


def get_extract_file():
    # 提取变量文件默认是 data/extract.yaml，也支持在配置文件里改成别的位置。
    extract_path = get_config().get("extract", {}).get("file", "data/extract.yaml")
    path = Path(extract_path)
    if not path.is_absolute():
        path = ROOT_DIR / path
    return path
