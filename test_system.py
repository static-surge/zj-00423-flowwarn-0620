import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime, timedelta
from app.database import SessionLocal
from app.services.predictor import CrowdPredictor
from app.services.warning_engine import WarningEngine
from app.services.dispatcher import DispatchAdvisor
from app.services.event_handler import EventHandler
from app.services.statistics import StatisticsAnalyzer
from app.models import Node


def test_prediction():
    print("\n" + "=" * 60)
    print("测试1: 客流预测")
    print("=" * 60)

    db = SessionLocal()
    predictor = CrowdPredictor(db)

    node = db.query(Node).filter(Node.node_type == "cable_car").first()
    print(f"\n对节点 [{node.name}] 进行24小时预测...")

    forecasts = predictor.predict_node_crowd(node.id, forecast_hours=24)

    high_crowd = [f for f in forecasts if f.predicted_crowd_score >= 0.7]
    print(f"✓ 生成 {len(forecasts)} 条预测")
    print(f"✓ 高拥挤时段({chr(8805)}0.7): {len(high_crowd)} 小时")

    if high_crowd:
        peak = max(forecasts, key=lambda f: f.predicted_crowd_score)
        print(f"✓ 峰值: {peak.predicted_crowd_level} "
              f"(得分 {peak.predicted_crowd_score:.2%}) "
              f"在 {peak.forecast_hour.strftime('%H:%M')}")

    db.close()
    return len(forecasts) > 0


def test_warnings():
    print("\n" + "=" * 60)
    print("测试2: 预警生成")
    print("=" * 60)

    db = SessionLocal()
    warning_engine = WarningEngine(db)
    dispatcher = DispatchAdvisor(db)

    from app.models import Forecast as ForecastModel
    from app.models import Node as NodeModel

    cable_car_node = db.query(NodeModel).filter(NodeModel.id == 1).first()
    trail_node = db.query(NodeModel).filter(NodeModel.id == 10).first()

    now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)

    high_risk_data = [
        (cable_car_node.id, 0.88, 0),
        (cable_car_node.id, 0.92, 1),
        (cable_car_node.id, 0.95, 2),
        (trail_node.id, 0.85, 0),
        (trail_node.id, 0.90, 1),
    ]

    for node_id, score, hour_offset in high_risk_data:
        node = db.query(NodeModel).filter(NodeModel.id == node_id).first()
        forecast = ForecastModel(
            node_id=node_id,
            forecast_hour=now + timedelta(hours=hour_offset),
            forecast_horizon=hour_offset,
            predicted_crowd_level="严重拥堵" if score >= 0.85 else "中度拥堵",
            predicted_crowd_score=score,
            predicted_passenger_count=int(node.capacity * score),
            predicted_occupancy=score,
            confidence=0.85,
            model_version="v1.0",
        )
        db.add(forecast)
    db.commit()
    print(f"✓ 已插入 {len(high_risk_data)} 条高风险预测数据")

    print(f"\n提前3小时扫描所有节点，生成预警...")
    warnings = warning_engine.generate_warnings(look_ahead_hours=3)

    active = warning_engine.get_active_warnings()
    print(f"✓ 生成 {len(warnings)} 条预警")
    print(f"✓ 当前活跃预警: {len(active)} 条")

    for w in active[:5]:
        print(f"  - [{w['level_cn']}] {w['type_cn']} - {w['node_name']}: {w['title']}")

    for warning in warnings:
        if warning.is_active:
            advices = dispatcher.generate_dispatch_advices(warning)
            print(f"✓ 为预警 [{warning.title}] 生成 {len(advices)} 条调度建议")
            for a in advices:
                print(f"    · [{a.advice_type_cn}] {a.title}")

    db.close()
    return len(active) > 0


def test_events():
    print("\n" + "=" * 60)
    print("测试3: 特殊事件处理")
    print("=" * 60)

    db = SessionLocal()
    event_handler = EventHandler(db)
    warning_engine = WarningEngine(db)

    print(f"\n1) 创建大雾天气事件...")
    weather_event = event_handler.create_weather_event(
        weather_condition="foggy",
        description="黄山景区出现大雾，能见度不足500米，步道通行速度下降",
        start_time=datetime.utcnow(),
        end_time=datetime.utcnow() + timedelta(hours=6),
        severity="high",
    )
    impact = event_handler.get_event_impact_summary(weather_event.id)
    print(f"✓ 天气事件创建，风险乘数: {weather_event.risk_multiplier}x")
    print(f"✓ 影响 {impact['affected_nodes_count']} 个节点，"
          f"生成 {impact['total_warnings_generated']} 条关联预警")

    print(f"\n2) 创建团队入园事件...")
    group_event = event_handler.create_group_arrival_event(
        group_size=200,
        description="大型旅行团200人预计上午10点从云谷寺入口入园",
        start_time=datetime.utcnow() + timedelta(hours=1),
        entry_node_id=1,
        severity="normal",
    )
    impact = event_handler.get_event_impact_summary(group_event.id)
    print(f"✓ 团队事件创建，200人团队，风险乘数: {group_event.risk_multiplier}x")

    print(f"\n3) 当前活跃事件:")
    active = event_handler.get_active_events()
    for e in active:
        print(f"  - [{e['type_cn']}] {e['title']} "
              f"(风险x{e['risk_multiplier']})")

    db.close()
    return len(active) > 0


def test_statistics():
    print("\n" + "=" * 60)
    print("测试4: 统计分析")
    print("=" * 60)

    db = SessionLocal()
    analyzer = StatisticsAnalyzer(db)

    print(f"\n1) 计算今日统计数据...")
    stats = analyzer.calculate_statistics("daily")
    print(f"✓ 预警总数: {stats.total_warnings}")
    print(f"✓ 预警命中率: {stats.warning_hit_rate:.2%}")
    print(f"✓ 平均拥堵时长: {stats.avg_congestion_duration:.1f} 分钟")
    print(f"✓ 平均调度响应: {stats.avg_response_minutes:.1f} 分钟")
    print(f"✓ 游客绕行比例: {stats.diversion_rate:.2%}")
    print(f"✓ 今日总客流: {stats.total_passenger_count}")

    print(f"\n2) 获取综合仪表盘...")
    dashboard = analyzer.get_comprehensive_dashboard()
    print(f"✓ 活跃预警: {dashboard['active_warnings']}")
    print(f"✓ 待处理调度: {dashboard['pending_advices']}")
    print(f"✓ 今日峰值客流: {dashboard['peak_visitors']}")
    print(f"✓ 预测准确率: {dashboard['forecast_accuracy']:.2%}")

    print(f"\n3) 7天预警命中率趋势...")
    trend = analyzer.get_warning_hit_rate_trend(days=7)
    for day in trend:
        print(f"  {day['date']}: {day['total_warnings']}次预警, "
              f"命中率 {day['hit_rate']:.2%}")

    db.close()
    return stats is not None


def main():
    print("\n" + "╔" + "═" * 58 + "╗")
    print("║" + " " * 15 + "黄山景区客流预警系统 - 功能测试" + " " * 15 + "║")
    print("╚" + "═" * 58 + "╝")

    tests = [
        ("客流预测", test_prediction),
        ("预警生成", test_warnings),
        ("事件处理", test_events),
        ("统计分析", test_statistics),
    ]

    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result, "✓ 通过" if result else "✗ 失败"))
        except Exception as e:
            print(f"\n✗ {name}测试出错: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False, "✗ 异常"))

    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    for name, success, status in results:
        print(f"  {name}: {status}")

    passed = sum(1 for _, s, _ in results if s)
    total = len(results)
    print(f"\n总计: {passed}/{total} 项测试通过")

    if passed == total:
        print("\n🎉 所有测试通过！系统运行正常。")
    else:
        print(f"\n⚠️  有 {total - passed} 项测试未通过。")

    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
