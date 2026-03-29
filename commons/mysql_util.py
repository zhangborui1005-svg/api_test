"""MySQL 操作工具。

当前项目里的数据库能力比较克制，只做三件事：
1. 建立连接。
2. 执行查询。
3. 执行增删改语句。

这样设计的好处是简单直接，比较适合接口测试场景。
"""

import logging

from commons.config_util import get_mysql_config

logger = logging.getLogger(__name__)

try:
    import pymysql
    from pymysql.cursors import DictCursor
except ImportError:  # pragma: no cover
    pymysql = None
    DictCursor = None


class MysqlUtil:
    """简单的 MySQL 封装。"""

    def __init__(self, config=None):
        self.config = config or get_mysql_config()
        self.connection = None

    @property
    def enabled(self):
        # 是否启用数据库能力，由 data/config.yaml 控制。
        return bool(self.config.get("enabled"))

    def connect(self):
        if not self.enabled:
            return None

        if pymysql is None:
            raise RuntimeError("PyMySQL is not installed. Please install the project requirements first.")

        if self.connection is None or not self.connection.open:
            self.connection = pymysql.connect(
                host=self.config.get("host"),
                port=int(self.config.get("port", 3306)),
                user=self.config.get("user"),
                password=self.config.get("password"),
                database=self.config.get("database"),
                charset=self.config.get("charset", "utf8mb4"),
                autocommit=self.config.get("autocommit", True),
                cursorclass=DictCursor,
            )
            logger.info("Connected to mysql database: %s", self.config.get("database"))

        return self.connection

    def query(self, sql):
        # 查询语句：通常用于断言数据库结果。
        connection = self.connect()
        if connection is None:
            raise RuntimeError("MySQL is disabled in data/config.yaml.")

        with connection.cursor() as cursor:
            logger.info("Execute mysql query: %s", sql)
            cursor.execute(sql)
            return cursor.fetchall()

    def execute(self, sql):
        # 执行语句：通常用于前置数据准备和后置清理。
        connection = self.connect()
        if connection is None:
            raise RuntimeError("MySQL is disabled in data/config.yaml.")

        with connection.cursor() as cursor:
            logger.info("Execute mysql statement: %s", sql)
            affected_rows = cursor.execute(sql)

        if not self.config.get("autocommit", True):
            connection.commit()

        return affected_rows

    def close(self):
        if self.connection and self.connection.open:
            self.connection.close()
            logger.info("Closed mysql connection.")
        self.connection = None
