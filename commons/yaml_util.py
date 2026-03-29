import logging
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)


class YamlUtil:
    """YAML 读写工具类。

    这个项目里，配置文件和测试用例都放在 YAML 中，
    所以这里相当于“最底层的数据读写工具”。
    """

    def __init__(self, file_path):
        self.file_path = Path(file_path)

    def read(self):
        # 文件不存在时直接返回 None，调用方自己决定给默认值还是报错。
        if not self.file_path.exists():
            logger.debug("YAML file does not exist: %s", self.file_path)
            return None

        with self.file_path.open(encoding="utf-8") as stream:
            data = yaml.safe_load(stream)

        logger.debug("Read YAML file %s: %s", self.file_path, data)
        return data

    def write(self, data):
        # 如果父目录不存在，先自动创建目录。
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

        with self.file_path.open("w", encoding="utf-8") as stream:
            yaml.safe_dump(data, stream, allow_unicode=True, sort_keys=False)

        logger.debug("Wrote YAML file %s: %s", self.file_path, data)
        return True

    def clear(self):
        # 约定：clear() 把 YAML 清空成空字典，而不是删文件。
        self.write({})
        return True

    def update(self, mapping):
        # update() 只适合“YAML 根节点是字典”的场景。
        data = self.read() or {}
        if not isinstance(data, dict):
            raise TypeError(f"YAML file {self.file_path} must contain a dict to support update().")

        data.update(mapping)
        self.write(data)
        return data
