# 黄山景区客流预警系统 — 现有实现流转图与关键判定

## 一、系统整体数据流

```mermaid
flowchart TD
    A[客流采集层<br/>DataCollector] -->|PassengerFlow / ParkingData / ShuttleData| B[预测计算层<br/>CrowdPredictor]
    B -->|Forecast| C[预警生成层<br/>WarningEngine]
    C -->|Warning| D[调度建议层<br/>DispatchAdvisor]
    D -->|DispatchAdvice| E[统计汇总层<br/>StatisticsAnalyzer]
    
    F[事件处理层<br/>EventHandler] -->|SpecialEvent / EventImpact| C
    F -->|risk_multiplier| B
    F -->|重新评估| C
    F -->|生成建议| D
    
    C --> E
    D --> E
    A --> E
    B --> E
    
    style A fill:#e1f5fe
    style B fill:#fff3e0
    style C fill:#ffebee
    style D fill:#f3e5f5
    style E fill:#e8f5e9
    style F fill:#fff9c4
```

---

## 二、各模块详细流转与关键代码参考

### 模块1：客流采集（DataCollector）

**文件**：[data_collector.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/services/data_collector.py)

#### 采集的三类原始数据

| 数据类型 | 采集方法 | 关键派生字段 |
|---|---|---|
| 客流（PassengerFlow） | `collect_passenger_flow()` | `crowd_density`、`entry_hour`、`preference_score` |
| 停车（ParkingData） | `collect_parking_data()` | `occupancy_rate`、`available_spots` |
| 摆渡车（ShuttleData） | `collect_shuttle_data()` | `load_rate` |

#### 关键派生计算

**人群密度 crowd_density**（第30行）：
```
crowd_density = min(1.0, passenger_count / node.capacity)
```

**景点偏好度 preference_score**（第167-214行 `_calculate_preference_score()`）：
- 取该节点过去30天、同一小时的平均客流 / 全部节点相同时段平均客流
- 归一化到 [0, 1]

---

### 模块2：预测计算（CrowdPredictor）

**文件**：[predictor.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/services/predictor.py)

#### 预测评分公式

`predicted_crowd_score` 由四因子加权求和，再叠加三类修正系数：

```mermaid
graph LR
    A[历史模式<br/>historical_pattern × 0.4] --> Z[base_score]
    B[近期趋势<br/>recent_trend × 0.3] --> Z
    C[天气因素<br/>weather_factor × 0.15] --> Z
    D[时段因素<br/>hour_factor × 0.15] --> Z
    Z --> E{× weekend_boost<br/>周末+20%}
    E --> F{× day_ahead_discount<br/>远期-5%/日,最低0.7}
    F --> G{× event_multiplier<br/>事件风险乘数}
    G --> H[final_score<br/>clamp 0~1]
```

#### 四因子详细逻辑

| 因子 | 方法 | 说明 |
|---|---|---|
| 历史模式（权重0.4） | `_get_historical_pattern()` | 过去14天、同小时、同星期几的 `crowd_density` 均值；无则取0.3 |
| 近期趋势（权重0.3） | `_get_recent_trend()` | 过去数小时最近12条数据的加权密度均值 × 趋势系数（线性权重，新数据权重更高） |
| 天气因素（权重0.15） | `_get_weather_factor()` | 查表：sunny×1.2、cloudy×1.0、rainy×0.6、foggy×0.5 |
| 时段因素（权重0.15） | `_get_hour_factor()` | 查表：0-5点低谷、8-11点高峰（0.9-1.0）、午后回落 |

#### 事件风险乘数

`_get_event_multiplier()`（第196-216行）：所有处于激活状态且时间覆盖的 `SpecialEvent` 的 `risk_multiplier` 连乘。

#### 输出等级映射（配置见 config.py）

```python
CROWD_LEVELS    = ["畅通", "轻度拥堵", "中度拥堵", "严重拥堵"]
CROWD_THRESHOLDS = [0.3,     0.6,          0.85,         1.0]
```

即 score < 0.3 → 畅通；0.3 ≤ score < 0.6 → 轻度拥堵；0.6 ≤ score < 0.85 → 中度拥堵；≥ 0.85 → 严重拥堵。

#### 置信度 confidence（第233-266行）

由数据完备度（50%）、时间衰减（30%，最远1小时衰减到0.5）、同星期匹配度（20%）加权，下限0.3。

---

### 模块3：预警生成（WarningEngine）

**文件**：[warning_engine.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/services/warning_engine.py)

#### 总体流程

```mermaid
flowchart TD
    A[generate_warnings] -->|遍历活跃节点| B[_check_node_warnings]
    B --> C[取当前小时 Forecast + 未来N小时最高 Forecast]
    C --> D{crowd_score 取两者较大值}
    D --> E[按 node_type 映射 warning_type]
    E --> F[_determine_warning_level]
    F -->|normal| G[不生成]
    F -->|caution/warning/danger| H{已有同类型活跃预警?}
    H -->|是| I[升级/降级现有预警]
    H -->|否| J[_create_warning 使用模板]
    J --> K[候选预警列表]
    I --> K
    K --> L[_aggregate_warnings 按区域+类型+级别归并]
    L --> M[输出最终预警]
```

#### 节点类型 → 预警类型映射（第311-319行）

| node_type | warning_type |
|---|---|
| `cable_car` | `cable_car`（缆车） |
| `trail` / `viewpoint` | `trail`（步道/观景台） |
| `parking` | `parking`（停车场） |
| `shuttle_stop` | `shuttle`（摆渡车） |

---

### 三、四类拥堵风险的判定阈值

#### 1. 缆车拥堵（cable_car）— 第358-364行

判定来源：**Forecast.predicted_crowd_score**（当前小时与未来3小时最高值取大）

| 等级 | 阈值 crowd_score | 含义 |
|---|---|---|
| caution（注意） | ≥ 0.65 | 预计排队时间较长 |
| warning（预警） | ≥ 0.80 | 排队严重 |
| danger（危险） | ≥ 0.90 | 已达极限状态 |

#### 2. 步道 / 观景台拥堵（trail）— 第365-371行

判定来源：**Forecast.predicted_crowd_score**（同上）

| 等级 | 阈值 crowd_score |
|---|---|
| caution（注意） | ≥ 0.60 |
| warning（预警） | ≥ 0.75 |
| danger（危险） | ≥ 0.90 |

#### 3. 停车场拥堵（parking）— 第372-381行

判定来源：**最新 ParkingData.occupancy_rate**（不取 Forecast，直接取最新实况）

| 等级 | 阈值 occupancy_rate |
|---|---|
| caution（注意） | ≥ 0.75 |
| warning（预警） | ≥ 0.90 |
| danger（危险） | ≥ 0.98 |

> ⚠️ **注意**：停车场预警不看预测，直接看实时占用率。

#### 4. 摆渡车运力不足（shuttle）— 第382-393行

判定来源：**最新 ShuttleData.load_rate** 和 **ShuttleData.waiting_passengers**（取最新实况）

| 等级 | 判定条件（满足任一） |
|---|---|
| caution（注意） | `load_rate ≥ 0.70` OR `waiting_passengers ≥ 20` |
| warning（预警） | `load_rate ≥ 0.85` OR `waiting_passengers ≥ 50` |
| danger（危险） | `load_rate ≥ 0.95` OR `waiting_passengers ≥ 100` |

> ⚠️ **注意**：摆渡车预警同样不看预测，直接看最新运载率与候车人数。

---

### 四、预警聚合逻辑

`_aggregate_warnings()`（第98-129行）：将同一 **区域(area) + 预警类型 + 预警等级** 的多个节点预警合并成一条聚合预警，原单节点预警置为非活跃。

聚合预警特征：
- `is_aggregated = True`
- `aggregated_node_ids` 存逗号分隔的节点ID
- 标题格式：`【N处】级别：节点1、节点2...`
- crowd_score 取各节点最大值，duration 取最大值

---

### 模块4：调度建议（DispatchAdvisor）

**文件**：[dispatcher.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/services/dispatcher.py)

#### 调度建议触发条件

每条活跃 Warning → 调用 `generate_dispatch_advices()`。若已有 pending 状态的同 Warning 建议则跳过。

#### 四类预警对应的调度建议矩阵

| 预警类型 | 触发等级 | 建议类型 | 说明 |
|---|---|---|---|
| **缆车 cable_car** | warning / danger | `route_change`（换路线） | 查找同区域其他步道作为替代路线 |
| 缆车 cable_car | danger | `delay_entry`（延迟入园） | 建议团队游客延迟2小时后入园 |
| **步道 trail** | warning / danger | `redirect`（分流） | 引导至同区域其他观景台/步道 |
| 步道 trail | danger | `route_change`（换路线） | 推荐区域替代登山路线 |
| **停车场 parking** | warning / danger | `redirect`（分流） | 引导至同区域其他停车场 |
| 停车场 parking | danger | `delay_entry`（延迟入园） | 建议自驾游客延迟3小时后入园 |
| **摆渡车 shuttle** | 所有等级 | `add_shuttle`（加车） | 根据 crowd_score 计算需新增班次 |
| 摆渡车 shuttle | warning / danger | `redirect`（分流） | 引导至同区域其他摆渡车站点 |

#### 建议优先级

模板基础优先级 1-5（`add_shuttle/route_change=3`, `redirect=4`, `delay_entry=5`）；danger 级预警再 +1，最高 5。

---

### 模块5：统计汇总（StatisticsAnalyzer）

**文件**：[statistics.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/services/statistics.py)

#### 汇总指标口径（`calculate_statistics`）

| 指标类别 | 字段 | 口径 |
|---|---|---|
| **预警统计** | `total_warnings` | 时段内预警数（聚合预警去重，已聚合节点的单预警不计） |
|  | `warning_hits` / `warning_misses` / `false_alarms` | 已验证预警的命中/漏报/误报数 |
|  | `warning_hit_rate` | hits / verified |
| **拥堵统计** | `avg_congestion_duration` | 各节点 crowd_density≥0.6 的连续时段（间隔≤1小时视为同一段）的平均时长（分钟） |
|  | `max_congestion_duration` | 最长单次拥堵时长 |
|  | `total_congestion_minutes` | 所有节点拥堵时长之和 |
| **调度统计** | `total_dispatches` / `accepted_dispatches` | 调度建议总数 / 已接受数 |
|  | `avg_response_minutes` | 从创建到接受的平均响应时间 |
| **分流统计** | `total_diversions` | 已执行 redirect/route_change 类型建议的 `diversion_count` 之和 |
|  | `diversion_rate` | total_diversions / 时段内总入园人数 |
| **客流统计** | `peak_passenger_count` | 时段内 `PassengerFlow.passenger_count` 最大值 |
|  | `total_passenger_count` | 时段内 `PassengerFlow.entry_count` 之和 |

#### 其他分析方法

| 方法 | 输出 |
|---|---|
| `get_warning_hit_rate_trend(days=7)` | 近7天每日预警命中趋势 |
| `get_congestion_heatmap()` | 每节点每小时平均 crowd_density（无实况则取 Forecast） |
| `get_forecast_accuracy()` | MAE + 误差<0.15 比例 |
| `get_dispatch_performance(days=7)` | 分建议类型的接受率、平均响应、总分流数 |
| `update_forecast_actuals()` | 回灌实际 crowd_density 到 Forecast.actual_crowd_score |
| `get_comprehensive_dashboard()` | 今日综合运营看板 |

---

### 模块6：事件处理（EventHandler）

**文件**：[event_handler.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/services/event_handler.py)

#### 三类事件及其风险乘数

| 事件类型 | 子类型 | risk_multiplier |
|---|---|---|
| **weather 天气** | foggy 大雾 | × 1.3 |
|  | rainy 降雨 | × 1.2 |
|  | heavy_rain 暴雨 | × 1.4 |
|  | snow 降雪 | × 1.5 |
|  | high_temp 高温 | × 1.15 |
| **group_arrival 团队入园** | small <50人 | × 1.15 |
|  | medium 50-99人 | × 1.3 |
|  | large 100-299人 | × 1.5 |
|  | extra_large ≥300人 | × 1.8 |
| **spot_closed 景点关闭** | temporary 临时关闭 | × 1.4 |
|  | maintenance 维护关闭 | × 1.6 |
|  | emergency 紧急关闭 | × 2.0 |

> 景点关闭事件会自动查找同区域附近的 trail / viewpoint / cable_car 节点一并纳入影响。

#### 事件触发的连锁反应

```mermaid
flowchart LR
    A[创建 SpecialEvent] --> B[快照受影响节点当前状态]
    B --> C[warning_engine.reevaluate_with_event<br/>score × risk_multiplier]
    C --> D[Forecast 评分批量更新]
    D --> E[生成新 Warning 或升级现有]
    E --> F[dispatcher 生成对应 DispatchAdvice]
    F --> G[记录 EventImpact: before → after 变化]
```

**EventImpact** 记录每个受影响节点的前后对比：拥堵评分/等级变化、预警数量变化、触发预警数、生成建议数与类型。

---

## 五、核心数据模型关系

```mermaid
erDiagram
    NODE ||--o{ PASSENGER_FLOW : has
    NODE ||--o{ PARKING_DATA : has
    NODE ||--o{ SHUTTLE_DATA : has
    NODE ||--o{ FORECAST : has
    NODE ||--o{ WARNING : has
    NODE ||--o{ DISPATCH_ADVICE : "targets"
    SPECIAL_EVENT ||--o{ WARNING : "related_event"
    SPECIAL_EVENT ||--o{ EVENT_IMPACT : has
    WARNING ||--o{ DISPATCH_ADVICE : generates
    PASSENGER_FLOW --> FORECAST : "回灌 actual_crowd_score"
```

| 模型 | 文件 | 说明 |
|---|---|---|
| Node | [node.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/node.py) | 景区节点（步道/观景台/停车场/缆车/摆渡车站） |
| PassengerFlow | [passenger_flow.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/passenger_flow.py) | 客流采集原始记录 |
| ParkingData | [parking.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/parking.py) | 停车场实况 |
| ShuttleData | [shuttle.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/shuttle.py) | 摆渡车实况 |
| Forecast | [forecast.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/forecast.py) | 客流预测结果（按小时） |
| Warning | [warning.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/warning.py) | 预警记录 |
| DispatchAdvice | [dispatch.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/dispatch.py) | 调度建议 |
| SpecialEvent | [event.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/event.py) | 特殊事件 |
| Statistics | [stats.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/stats.py) | 统计汇总记录 |
| EventImpact | [event_impact.py](file:///Users/ding/Documents/SOLOCODE%203/0620/macmini/zj-00423-flowwarn-5/app/models/event_impact.py) | 事件前后节点拥堵影响对比 |

---

## 六、关键阈值速查表

| 判定场景 | 数据来源 | caution | warning | danger |
|---|---|---|---|---|
| **缆车排队** | Forecast crowd_score | ≥ 0.65 | ≥ 0.80 | ≥ 0.90 |
| **步道/观景台拥堵** | Forecast crowd_score | ≥ 0.60 | ≥ 0.75 | ≥ 0.90 |
| **停车场满载** | ParkingData occupancy_rate | ≥ 0.75 | ≥ 0.90 | ≥ 0.98 |
| **摆渡车运力** | ShuttleData load_rate OR waiting | ≥ 0.70 / ≥ 20 | ≥ 0.85 / ≥ 50 | ≥ 0.95 / ≥ 100 |
| **客流等级**（预测） | Forecast score | 畅通<0.3 | 轻度0.3-0.6 / 中度0.6-0.85 | 严重≥0.85 |
| **拥堵时长统计** | PassengerFlow crowd_density | — | ≥ 0.6 视为拥堵时段 | — |
