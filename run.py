"""项目运行入口。

适合新手先从这个文件开始看：
1. 先执行 pytest，跑完 tests 目录下的测试用例。
2. 如果本机安装了 allure 命令，再把 temps 里的原始结果生成成 HTML 报告。
"""

import shutil
import subprocess

import pytest


if __name__ == "__main__":
    # pytest.main() 会读取 pytest.ini，并自动发现 tests 目录下的用例。
    exit_code = pytest.main()

    # allure 是一个单独的命令行工具，不是单纯安装 Python 包就一定能用。
    allure_cmd = shutil.which("allure")

    if allure_cmd:
        # temps: pytest/allure 产生的原始结果目录
        # reports: 最终可打开的 HTML 报告目录
        subprocess.run(
            [allure_cmd, "generate", "./temps", "-o", "./reports", "--clean"],
            check=False,
        )
    else:
        print("Allure command not found. Raw result files are still available in ./temps.")

    raise SystemExit(exit_code)
