# API Framework 学习指南

这份文档是给刚接触这个项目的同学准备的。你可以把它当成“项目导读”，先看完再去读代码，会轻松很多。

## 1. 这是一个什么项目

这是一个基于 `pytest + requests + allure + YAML` 的轻量级接口自动化测试框架。

它的核心思路很简单：

1. 测试数据写在 YAML 里。
2. pytest 负责执行测试。
3. `RequestUtil` 负责发请求。
4. `ExtractUtil` 负责做接口关联。
5. `AssertUtil` 负责断言。
6. `MysqlUtil` 负责数据库校验。

如果你以前没接触过框架，可以先把它理解成一句话：

“这是一个帮你批量执行接口测试用例，并自动生成测试报告的工具项目。”

## 2. 项目目录怎么理解

下面是学习时最应该关注的目录和文件：

- `run.py`
  运行入口。它会启动 pytest，并在本机装有 Allure 命令时生成报告。

- `pytest.ini`
  pytest 的全局配置，比如测试目录、日志格式、Allure 原始结果输出目录。

- `conftest.py`
  pytest 的全局夹具文件。这里负责准备测试环境，比如清空提取变量、创建请求对象、数据库对象等。

- `commons/`
  公共工具目录，相当于这个框架的“发动机”。

- `data/config.yaml`
  全局配置文件，存放 `base_url`、公共参数、数据库配置等。

- `data/extract.yaml`
  运行过程中动态保存提取变量的地方，比如 `token`、`order_id`。

- `tests/test_api.yaml`
  测试数据文件。每个 `-` 开头的块就是一条接口测试用例。

- `tests/test_api.py`
  真正执行 YAML 用例的测试代码。它会把 YAML 逐条加载后交给框架去跑。

- `temps/`
  Allure 原始结果目录。每次测试后会生成很多 json 和附件文件。

- `reports/`
  Allure HTML 报告目录。

- `logs/frame.log`
  运行日志文件。

## 3. 一次测试到底是怎么跑起来的

建议你按下面顺序理解执行链路：

### 第一步：从 `run.py` 启动

执行：

```bash
python run.py
```

`run.py` 会先调用 `pytest.main()`，也就是让 pytest 接管后续流程。

如果系统里有 `allure` 命令，它还会把 `temps/` 中的结果生成到 `reports/`。

### 第二步：pytest 读取 `pytest.ini`

`pytest.ini` 告诉 pytest：

- 测试目录在 `tests`
- 测试文件名格式是 `test_*.py`
- Allure 原始结果输出到 `./temps`
- 日志写入 `./logs/frame.log`

这一步就像是在告诉 pytest：“你要去哪里找测试，以及怎么记日志。”

### 第三步：pytest 先执行 `conftest.py`

`conftest.py` 里的 fixture 会在测试前后自动执行。

这里做了几件关键的准备工作：

1. 创建日志目录和临时目录。
2. 清空 `extract.yaml`。
3. 重置请求会话 `requests.Session`。
4. 提供 `api_client` 给测试函数发送请求。
5. 提供 `db_connection` 给测试函数做数据库校验。
6. 如果用例定义了 `setup_sql` / `teardown_sql`，就在用例前后执行。

## 4. 测试代码和测试数据是怎么配合的

### `tests/test_api.py` 做了什么

这个文件本身没有手写很多测试逻辑，它更像一个“调度器”。

它会：

1. 找到同目录下的 `test_api.yaml`
2. 读取里面所有用例
3. 用 `pytest.mark.parametrize` 把 YAML 数据参数化
4. 每条 YAML 用例都会执行一次 `test_ecommerce_flow`

所以你可以理解为：

“`test_api.py` 是执行器，`test_api.yaml` 是数据源。”

### `tests/test_api.yaml` 长什么样

每条 YAML 用例通常包含：

- `id`
  用例编号

- `title`
  用例标题

- `request`
  请求信息，例如方法、路径、参数、请求体

- `extract`
  从响应中提取变量

- `validate`
  响应断言

- `db_validate`
  数据库断言，可选

## 5. 框架最核心的 4 个工具类

### 5.1 `RequestUtil`：负责发请求

它做的事情比“直接 requests.post()”多一些：

1. 自动拼接 `base_url`
2. 自动合并公共参数
3. 自动把 `{{变量}}` 替换成真实值
4. 自动记录请求日志和响应日志
5. 自动把请求/响应挂到 Allure 报告

比如 YAML 里写：

```yaml
request:
  method: POST
  url: /shop/api.php
  params:
    s: order/detail
  json:
    id: "{{order_id}}"
```

在发送前，`{{order_id}}` 会被替换成前面提取到的真实订单号。

### 5.2 `ExtractUtil`：负责接口关联

这是接口自动化里非常关键的部分。

例如：

1. 登录接口返回 `token`
2. 订单列表接口返回 `order_id`
3. 后面的接口又需要带上 `token` 和 `order_id`

这时就可以用 `extract`：

```yaml
extract:
  token:
    jsonpath: $.data.token
```

提取出来的值会写进 `data/extract.yaml`。

后面再写：

```yaml
id: "{{order_id}}"
```

框架就会自动替换。

### 5.3 `AssertUtil`：负责断言

当前项目里支持几种常见断言：

- `status_code`
  校验 HTTP 状态码

- `equals`
  精确相等

- `contains`
  包含关系

- `not_empty`
  非空校验

例如：

```yaml
validate:
  - status_code: 200
  - equals:
      jsonpath: $.code
      expected: 0
```

意思就是：

1. HTTP 状态码必须是 200
2. 返回 JSON 里的 `code` 字段必须等于 0

### 5.4 `MysqlUtil`：负责数据库操作

如果你未来要做更完整的接口测试，数据库断言会很常见。

这个类目前支持：

1. 连接数据库
2. 执行查询
3. 执行增删改

但默认在 [data/config.yaml](C:/Users/联想/Desktop/api_framework轻量封装/data/config.yaml) 里是关闭的：

```yaml
mysql:
  enabled: false
```

所以你现在看到的这套示例用例还没有真正启用数据库断言。

## 6. 变量关联是这个项目最值得先学会的点

你可以重点观察这几条用例：

1. `user_login`
   提取 `token`

2. `goods_detail`
   提取 `goods_id`

3. `order_index`
   提取 `order_id`

4. `cart_save` / `buy_index` / `order_detail`
   使用前面提取到的变量

这就是典型的“接口链路测试”。

也就是说，这个项目不是每条接口都孤立测试，而是把多个接口串起来，模拟真实业务流程。

## 7. 一个完整的用例流转示例

以 `order_detail` 为例，你可以这样理解：

1. 前面的 `goods_detail` 提取了 `goods_id`
2. 前面的 `order_index` 提取了 `order_id`
3. 当前用例里写了：

```yaml
json:
  id: "{{order_id}}"
```

4. `RequestUtil` 在发请求前会调用 `ExtractUtil.render_data()`
5. `{{order_id}}` 被替换成真实值
6. 请求发出后返回响应
7. `AssertUtil` 再校验：
   - 返回码是否为 0
   - 返回的订单 id 是否等于 `{{order_id}}`
   - 返回商品 id 是否等于 `{{goods_id}}`

这就是整个闭环。

## 8. 作为新手，你应该按什么顺序学

推荐你按这个顺序看代码：

1. 先看 [run.py](C:/Users/联想/Desktop/api_framework轻量封装/run.py)
   先知道项目从哪里启动。

2. 再看 [pytest.ini](C:/Users/联想/Desktop/api_framework轻量封装/pytest.ini)
   了解 pytest 的基础配置。

3. 然后看 [tests/test_api.py](C:/Users/联想/Desktop/api_framework轻量封装/tests/test_api.py)
   先知道“谁在执行 YAML”。

4. 再看 [tests/test_api.yaml](C:/Users/联想/Desktop/api_framework轻量封装/tests/test_api.yaml)
   学会一条用例怎么写。

5. 然后看 [commons/request_util.py](C:/Users/联想/Desktop/api_framework轻量封装/commons/request_util.py)
   理解请求怎么被统一封装。

6. 再看 [commons/extract_util.py](C:/Users/联想/Desktop/api_framework轻量封装/commons/extract_util.py)
   理解变量提取和替换。

7. 再看 [commons/assert_util.py](C:/Users/联想/Desktop/api_framework轻量封装/commons/assert_util.py)
   理解断言怎么做。

8. 最后看 [conftest.py](C:/Users/联想/Desktop/api_framework轻量封装/conftest.py)
   理解 fixture 和环境准备。

## 9. 你现在最值得动手练的 3 个小练习

### 练习 1：新增一条最简单的接口用例

在 `tests/test_api.yaml` 里复制一条现有用例，改成你自己的接口参数，跑通一次。

### 练习 2：自己做一次变量提取

比如先调用登录接口提取 `token`，再在后续接口里使用 `{{token}}`。

### 练习 3：增加一种断言

例如对返回里的某个标题、商品 id、订单数量增加 `equals` 或 `contains` 校验。

## 10. 你可以先不用纠结的内容

刚入门时，这些可以先不深究：

- `allure.dynamic.*`
  先知道它是“生成测试报告分组信息”就够了。

- `@pytest.fixture`
  先知道它是“给测试准备公共资源”就够了。

- `lru_cache`
  先知道它是“减少重复读配置文件”就够了。

## 11. 一句话总结这个项目

这个项目本质上是：

“把接口测试中最常用的动作，比如发请求、提取变量、断言结果、生成报告，封装成统一流程，然后用 YAML 来管理测试数据。”

如果你愿意，下一步我可以继续帮你做两件很适合新手入门的事：

1. 带你逐行精讲一遍 `tests/test_api.py`
2. 带你手把手新增第一条自己的接口用例
