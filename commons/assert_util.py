import json
import re

import allure
import jsonpath

from commons.extract_util import ExtractUtil


class AssertUtil:
    """断言工具类。

    当前项目支持两大类断言：
    1. 响应断言：校验接口返回值。
    2. 数据库断言：校验数据库中的结果。
    """

    @classmethod
    def assert_response(cls, response, rules):
        # rules 是 YAML 里的 validate 列表，支持 status_code / equals / contains / not_empty。
        for index, rule in enumerate(rules or [], start=1):
            if "status_code" in rule:
                expected = ExtractUtil.render_data(rule["status_code"])
                actual = response.status_code
                assert actual == expected, (
                    f"[response validate #{index}] status_code expected {expected}, got {actual}"
                )
                continue

            if "equals" in rule:
                spec = rule["equals"]
                actual = cls._get_response_value(response, spec)
                expected = ExtractUtil.render_data(spec["expected"])
                assert actual == expected, (
                    f"[response validate #{index}] expected {expected}, got {actual}"
                )
                continue

            if "contains" in rule:
                spec = rule["contains"]
                actual = cls._get_response_value(response, spec)
                expected = ExtractUtil.render_data(spec["expected"])
                if isinstance(actual, (list, tuple, set)):
                    assert expected in actual, (
                        f"[response validate #{index}] {expected} not found in {actual}"
                    )
                else:
                    assert str(expected) in str(actual), (
                        f"[response validate #{index}] {expected} not found in {actual}"
                    )
                continue

            if "not_empty" in rule:
                spec = rule["not_empty"]
                actual = cls._get_response_value(response, spec)
                assert actual not in (None, "", [], {}, ()), (
                    f"[response validate #{index}] actual value is empty"
                )
                continue

            raise AssertionError(f"Unsupported response validator: {rule}")

    @classmethod
    def assert_database(cls, db, rules):
        if not rules:
            return

        if not db.enabled:
            raise AssertionError(
                "db_validate is configured, but mysql.enabled is false in data/config.yaml."
            )

        for index, rule in enumerate(rules, start=1):
            # SQL 里也支持 {{变量}} 替换。
            sql = ExtractUtil.render_data(rule["sql"])
            rows = db.query(sql)
            allure.attach(
                json.dumps(rows, ensure_ascii=False, indent=2, default=str),
                name=f"db_validate_{index}",
                attachment_type=allure.attachment_type.JSON,
            )

            expected_count = rule.get("expected_count")
            if expected_count is not None:
                expected_count = ExtractUtil.render_data(expected_count)
                assert len(rows) == expected_count, (
                    f"[db validate #{index}] expected_count {expected_count}, got {len(rows)}"
                )

            expected = ExtractUtil.render_data(rule.get("expected", {}))
            if expected:
                row_index = int(rule.get("row_index", 0))
                assert rows, f"[db validate #{index}] query returned no rows"
                assert row_index < len(rows), (
                    f"[db validate #{index}] row_index {row_index} is out of range"
                )
                row = rows[row_index]
                for column, expected_value in expected.items():
                    actual_value = row.get(column)
                    assert actual_value == expected_value, (
                        f"[db validate #{index}] column {column} expected {expected_value}, "
                        f"got {actual_value}"
                    )

    @classmethod
    def _get_response_value(cls, response, spec):
        if "jsonpath" in spec:
            # equals/contains/not_empty 最终都会先从响应中取到一个“实际值”再比较。
            data = response.json()
            result = jsonpath.jsonpath(data, spec["jsonpath"])
            if result in (False, None, []):
                raise AssertionError(f"jsonpath assertion failed: {spec['jsonpath']}")
            return result if spec.get("many") else result[0]

        if "regex" in spec:
            source_text = cls._get_source_text(response, spec.get("source", "text"))
            match = re.search(spec["regex"], source_text)
            if not match:
                raise AssertionError(f"regex assertion failed: {spec['regex']}")
            return match.group(spec.get("group", 1))

        if "source" in spec:
            return cls._get_source_text(response, spec["source"])

        raise KeyError("Assertion spec must define 'jsonpath', 'regex', or 'source'.")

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
        raise ValueError(f"Unsupported assertion source: {source}")
