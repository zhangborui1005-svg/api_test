import logging
from pathlib import Path

import allure
import pytest

from commons.assert_util import AssertUtil
from commons.config_util import get_project_config
from commons.extract_util import ExtractUtil
from commons.yaml_util import YamlUtil

logger = logging.getLogger(__name__)
# 当前测试模块对应的 YAML 文件，约定：代码文件和数据文件同名放在一起。
case_file = Path(__file__).with_name("test_api.yaml")
# 读取 YAML 中的所有用例，最终会被 pytest 参数化成多条测试。
case_data = YamlUtil(case_file).read() or []
project_name = get_project_config().get("name", "Ecommerce API Automation")


def _case_ids():
    # 给 pytest 参数化用例生成更友好的显示名称。
    ids = []
    for index, case_info in enumerate(case_data, start=1):
        ids.append(case_info.get("id") or case_info.get("title") or f"case_{index}")
    return ids


@pytest.mark.api
@pytest.mark.parametrize("case_info", case_data, ids=_case_ids())
def test_ecommerce_flow(case_info, api_client, db_connection, case_cleanup):
    # 这里的 case_info 就是 YAML 里的一整条用例字典。
    logger.info("Start case: %s", case_info.get("title"))

    # 动态设置 Allure 报告中的层级信息，便于分类查看。
    allure.dynamic.epic(case_info.get("epic", project_name))
    allure.dynamic.feature(case_info.get("feature", "Ecommerce API"))
    allure.dynamic.story(case_info.get("story", case_info.get("id", "Unnamed Case")))
    allure.dynamic.title(case_info.get("title", case_info.get("id", "Unnamed Case")))

    # 一条用例的标准执行链路：发请求 -> 提取变量 -> 做断言 -> 做数据库断言。
    response = api_client.send_request(case_info["request"])
    ExtractUtil.extract_from_response(response, case_info.get("extract"))
    AssertUtil.assert_response(response, case_info.get("validate"))
    AssertUtil.assert_database(db_connection, case_info.get("db_validate"))

    logger.info("Finish case: %s", case_info.get("title"))
