# 规则语言

新规则使用 schema_version 1.1，显式声明 fields、extractors、checks、rule_set_id 与 major.minor.patch 格式版本。完整模式见 [Policy schema](../../src/verisight/schemas/Policy.1.1.json)，原创建议见 [规则文件](../../examples/product-label-review/rules/rules.yaml)。1.0 无类型声明格式保留兼容。

输入 applicability/requirements 分别映射到规范 IR 的 applies_when/assertion。unless 表示例外，depends_on 声明依赖，ref 复用依赖的真值与证据。就绪规则中较高 priority 先执行。重复 ID、未知字段/算子、无效版本、循环、非法引用、类型及单位不符均拒绝。

| 算子 | 语义 |
|---|---|
| all / any / not | children，not 必须一个子项；三值逻辑 |
| required | fact；存在为真，明确缺失为假，其余未知 |
| equals | left 与 right 字段或 value 字面量，严格标量相等 |
| contains | 字符串包含；case_sensitive 默认 true |
| regex | 整串匹配；字面模式最多 256 字符，输入最多 100000 字符，25 ms 超时 |
| date_before / date_after | 日期字段或 ISO 字面量；inclusive 默认 false |
| numeric_compare | eq/ne/lt/le/gt/ge；单位和非负容差必须显式提供 |
| date_valid | 字符串必须为 YYYY-MM-DD 且日历有效 |
| eq_normalized | NFKC、大小写折叠、空白折叠，保留标点和 O/0 |
| ref | check_id，同时建立执行依赖 |

还支持紧凑别名 exists、eq、ne、date_gte、number_gte、number_lte。数字通过 Decimal 比较，不隐式转换单位，布尔值不是数字。eq 使用绝对容差，gt/lt 必须超过容差，ge/le 允许容差。声明 date 的无效值是输入错误；若希望格式错误构成业务违反，应声明 string 并用 date_valid。

最多 100 条检查、每个表达式 128 节点、总计 512 节点。YAML 最多 128000 字节、嵌套 12 层，禁止别名、重复/非字符串键和可执行标签。算子注册表封闭；扩展必须修改类型、验证器、执行器，更新版本/schema 并补真实行为与安全测试。

不适用或例外成立时记录 not_applicable/true；适用范围未知则 unknown。缺少要求的证据角色会降为 unknown。false 优先汇总 reject，其次 unknown 为 ambiguous，否则 pass。系统错误独立记录 execution_status=error、label=null。
