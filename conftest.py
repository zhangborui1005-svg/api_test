"""pytest 的全局夹具配置文件。

这个文件的作用可以理解成：
1. 在整个测试开始前，帮我们准备环境。
2. 在测试执行时，把常用对象注入给测试函数。
3. 在测试结束后，帮我们做收尾工作。
"""

import logging

import pytest

from commons.config_util import LOG_DIR, TEMP_DIR
from commons.extract_util import ExtractUtil
from commons.mysql_util import MysqlUtil
from commons.request_util import RequestUtil

logger = logging.getLogger(__name__)


@pytest.fixture(scope="session", autouse=True)
def framework_env():
    # session + autouse 表示：整轮测试只执行一次，而且不用手动传参也会自动生效。
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    # 每次运行前清空提取变量，避免上一次运行残留的数据影响本次结果。
    ExtractUtil.clear()

    # 重置 requests.Session，确保 cookie/session 状态是干净的。
    RequestUtil.reset_session()
    logger.info("Test session started. extract.yaml has been cleared.")
    yield

    # 整轮测试结束后再重置一次 session，属于环境善后。
    RequestUtil.reset_session()
    logger.info("Test session finished.")


@pytest.fixture(scope="session")
def api_client():
    # 给测试函数提供统一的请求对象。
    return RequestUtil()


@pytest.fixture(scope="session")
def db_connection():
    # 给测试函数提供数据库工具。
    # 注意：只有 data/config.yaml 里 mysql.enabled=true 时，数据库功能才真正启用。
    db = MysqlUtil()
    yield db
    db.close()


@pytest.fixture
def case_cleanup(request, db_connection):
    # request.node 里能拿到当前参数化后的用例数据。
    callspec = getattr(request.node, "callspec", None)
    case_info = callspec.params.get("case_info", {}) if callspec else {}
    setup_sql = case_info.get("setup_sql") or []
    teardown_sql = case_info.get("teardown_sql") or []

    if setup_sql or teardown_sql:
        # 用例里既然配置了前置/后置 SQL，就必须保证数据库功能已开启。
        if not db_connection.enabled:
            pytest.fail(
                "This case defines setup_sql/teardown_sql, but mysql.enabled is false in data/config.yaml."
            )

        # 用例执行前，先做初始化 SQL。
        for sql in setup_sql:
            db_connection.execute(ExtractUtil.render_data(sql))

    yield

    if teardown_sql:
        # 用例执行后，再做清理 SQL。
        for sql in teardown_sql:
            db_connection.execute(ExtractUtil.render_data(sql))
