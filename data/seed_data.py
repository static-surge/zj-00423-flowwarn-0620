import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import datetime, timedelta
import random
import numpy as np

from app.database import SessionLocal, Base, engine
from app.models import Node, PassengerFlow, ParkingData, ShuttleData
from app.services.data_collector import DataCollector

Base.metadata.create_all(bind=engine)


HUANGSHAN_NODES = [
    {"name": "云谷寺缆车下站", "node_type": "cable_car", "area": "后山", "capacity": 800, "lat": 30.1419, "lng": 118.1716},
    {"name": "白鹅岭缆车上站", "node_type": "cable_car", "area": "后山", "capacity": 800, "lat": 30.1467, "lng": 118.1764},
    {"name": "慈光阁缆车下站", "node_type": "cable_car", "area": "前山", "capacity": 1000, "lat": 30.1234, "lng": 118.1678},
    {"name": "玉屏楼缆车上站", "node_type": "cable_car", "area": "前山", "capacity": 1000, "lat": 30.1289, "lng": 118.1723},
    {"name": "始信峰观景台", "node_type": "viewpoint", "area": "后山", "capacity": 500, "lat": 30.1498, "lng": 118.1801},
    {"name": "光明顶观景台", "node_type": "viewpoint", "area": "核心景区", "capacity": 800, "lat": 30.1367, "lng": 118.1734},
    {"name": "迎客松观景台", "node_type": "viewpoint", "area": "前山", "capacity": 600, "lat": 30.1298, "lng": 118.1739},
    {"name": "飞来石观景台", "node_type": "viewpoint", "area": "西海", "capacity": 400, "lat": 30.1389, "lng": 118.1689},
    {"name": "排云亭观景台", "node_type": "viewpoint", "area": "西海", "capacity": 350, "lat": 30.1412, "lng": 118.1656},
    {"name": "云谷寺-白鹅岭步道", "node_type": "trail", "area": "后山", "capacity": 1200, "lat": 30.1445, "lng": 118.1742},
    {"name": "慈光阁-半山寺步道", "node_type": "trail", "area": "前山", "capacity": 1500, "lat": 30.1262, "lng": 118.1701},
    {"name": "百步云梯步道", "node_type": "trail", "area": "前山", "capacity": 600, "lat": 30.1312, "lng": 118.1718},
    {"name": "西海大峡谷步道", "node_type": "trail", "area": "西海", "capacity": 800, "lat": 30.1395, "lng": 118.1667},
    {"name": "鳌鱼峰步道", "node_type": "trail", "area": "核心景区", "capacity": 500, "lat": 30.1345, "lng": 118.1729},
    {"name": "南大门停车场", "node_type": "parking", "area": "山下", "capacity": 1200, "lat": 30.1023, "lng": 118.1645},
    {"name": "东岭停车场", "node_type": "parking", "area": "山下", "capacity": 800, "lat": 30.1078, "lng": 118.1689},
    {"name": "寨西换乘中心停车场", "node_type": "parking", "area": "山下", "capacity": 1500, "lat": 30.1012, "lng": 118.1612},
    {"name": "云谷寺停车场", "node_type": "parking", "area": "后山", "capacity": 300, "lat": 30.1408, "lng": 118.1701},
    {"name": "慈光阁停车场", "node_type": "parking", "area": "前山", "capacity": 250, "lat": 30.1221, "lng": 118.1656},
    {"name": "寨西换乘中心站", "node_type": "shuttle_stop", "area": "山下", "capacity": 200, "lat": 30.1015, "lng": 118.1615},
    {"name": "南大门站", "node_type": "shuttle_stop", "area": "山下", "capacity": 150, "lat": 30.1025, "lng": 118.1648},
    {"name": "云谷寺站", "node_type": "shuttle_stop", "area": "后山", "capacity": 180, "lat": 30.1412, "lng": 118.1708},
    {"name": "慈光阁站", "node_type": "shuttle_stop", "area": "前山", "capacity": 160, "lat": 30.1225, "lng": 118.1659},
]

SHUTTLE_ROUTES = [
    {"route_id": "S1", "name": "寨西-云谷寺线", "stops": [20, 22]},
    {"route_id": "S2", "name": "寨西-慈光阁线", "stops": [20, 23]},
    {"route_id": "S3", "name": "南大门-云谷寺线", "stops": [21, 22]},
]

WEATHER_SCENARIOS = [
    {"date_offset": 0, "weather": "sunny", "temp_range": (18, 28), "multiplier": 1.2},
    {"date_offset": 1, "weather": "cloudy", "temp_range": (15, 24), "multiplier": 1.0},
    {"date_offset": 2, "weather": "rainy", "temp_range": (12, 18), "multiplier": 0.6},
    {"date_offset": 3, "weather": "foggy", "temp_range": (10, 16), "multiplier": 0.5},
    {"date_offset": 4, "weather": "sunny", "temp_range": (20, 30), "multiplier": 1.3},
    {"date_offset": 5, "weather": "cloudy", "temp_range": (16, 25), "multiplier": 1.05},
    {"date_offset": 6, "weather": "sunny", "temp_range": (22, 32), "multiplier": 1.25},
]

HOUR_WEIGHTS = {
    0: 0.02, 1: 0.01, 2: 0.01, 3: 0.01, 4: 0.02, 5: 0.05,
    6: 0.15, 7: 0.4, 8: 0.75, 9: 0.95, 10: 1.0, 11: 0.98,
    12: 0.85, 13: 0.88, 14: 0.92, 15: 0.85, 16: 0.7, 17: 0.5,
    18: 0.3, 19: 0.15, 20: 0.08, 21: 0.05, 22: 0.03, 23: 0.02,
}


def create_nodes(db):
    for i, node_data in enumerate(HUANGSHAN_NODES, 1):
        node = Node(
            id=i,
            name=node_data["name"],
            node_type=node_data["node_type"],
            area=node_data["area"],
            capacity=node_data["capacity"],
            latitude=node_data["lat"],
            longitude=node_data["lng"],
            description=f"黄山景区{node_data['area']}区域{node_data['name']}",
            is_active=True,
        )
        db.add(node)
    db.commit()
    print(f"Created {len(HUANGSHAN_NODES)} nodes")


def generate_passenger_flows(db, start_date):
    collector = DataCollector(db)
    total_flows = 0

    for scenario in WEATHER_SCENARIOS:
        base_date = start_date + timedelta(days=scenario["date_offset"])
        weather = scenario["weather"]
        multiplier = scenario["multiplier"]
        temp_min, temp_max = scenario["temp_range"]

        is_weekend = base_date.weekday() >= 5
        weekend_mult = 1.3 if is_weekend else 1.0

        for node_id in range(1, 20):
            node = db.query(Node).filter(Node.id == node_id).first()
            if not node:
                continue

            base_traffic = node.capacity * 0.6 * multiplier * weekend_mult

            if node.node_type == "cable_car":
                base_traffic *= 1.1
            elif node.node_type == "viewpoint":
                base_traffic *= 0.9
            elif node.node_type == "trail":
                base_traffic *= 1.0
            elif node.node_type == "parking":
                base_traffic *= 0.8

            for hour in range(24):
                hour_weight = HOUR_WEIGHTS.get(hour, 0.1)
                random_factor = 0.85 + random.random() * 0.3

                passenger_count = int(base_traffic * hour_weight * random_factor)
                entry_count = int(passenger_count * (0.3 + random.random() * 0.4))
                exit_count = max(0, passenger_count - entry_count + int(random.random() * 20))

                if node.node_type == "viewpoint":
                    avg_stay = 15 + random.random() * 25
                elif node.node_type == "trail":
                    avg_stay = 30 + random.random() * 60
                else:
                    avg_stay = 5 + random.random() * 15

                temperature = temp_min + (temp_max - temp_min) * (hour - 6) / 12 if 6 <= hour <= 18 else temp_min
                temperature = max(temp_min, min(temp_max, temperature))

                timestamp = base_date.replace(hour=hour, minute=0, second=0, microsecond=0)

                try:
                    collector.collect_passenger_flow(
                        node_id=node_id,
                        timestamp=timestamp,
                        passenger_count=passenger_count,
                        entry_count=entry_count,
                        exit_count=exit_count,
                        avg_stay_minutes=round(avg_stay, 1),
                        weather_condition=weather,
                        temperature=round(temperature, 1),
                        data_source=random.choice(["camera", "wifi", "gps", "ticket"]),
                    )
                    total_flows += 1
                except Exception as e:
                    print(f"Error creating flow for node {node_id} at {timestamp}: {e}")

        print(f"Generated flows for {base_date.strftime('%Y-%m-%d')} ({weather})")

    print(f"Total passenger flows created: {total_flows}")


def generate_parking_data(db, start_date):
    total_parking = 0

    for scenario in WEATHER_SCENARIOS:
        base_date = start_date + timedelta(days=scenario["date_offset"])
        weather = scenario["weather"]
        multiplier = scenario["multiplier"]

        is_weekend = base_date.weekday() >= 5
        weekend_mult = 1.3 if is_weekend else 1.0

        parking_nodes = db.query(Node).filter(Node.node_type == "parking").all()

        for node in parking_nodes:
            base_occupancy = node.capacity * 0.5 * multiplier * weekend_mult

            for hour in range(24):
                hour_weight = HOUR_WEIGHTS.get(hour, 0.1)
                random_factor = 0.8 + random.random() * 0.4

                occupied = int(base_occupancy * hour_weight * random_factor)
                occupied = min(node.capacity, max(0, occupied))

                entry_count = int(occupied * 0.1 * random_factor)
                exit_count = max(0, int(occupied * 0.08 * (0.5 + random.random())))

                if occupied / node.capacity > 0.9:
                    queue_length = int((occupied / node.capacity - 0.9) * 50)
                else:
                    queue_length = 0

                avg_parking = 60 + random.random() * 120

                timestamp = base_date.replace(hour=hour, minute=0, second=0, microsecond=0)

                parking = ParkingData(
                    node_id=node.id,
                    timestamp=timestamp,
                    total_spots=node.capacity,
                    occupied_spots=occupied,
                    available_spots=node.capacity - occupied,
                    occupancy_rate=round(occupied / node.capacity, 4),
                    entry_count=entry_count,
                    exit_count=exit_count,
                    avg_parking_minutes=round(avg_parking, 1),
                    queue_length=queue_length,
                )
                db.add(parking)
                total_parking += 1

    db.commit()
    print(f"Total parking records created: {total_parking}")


def generate_shuttle_data(db, start_date):
    total_shuttle = 0

    for scenario in WEATHER_SCENARIOS:
        base_date = start_date + timedelta(days=scenario["date_offset"])
        multiplier = scenario["multiplier"]

        is_weekend = base_date.weekday() >= 5
        weekend_mult = 1.25 if is_weekend else 1.0

        for route in SHUTTLE_ROUTES:
            for stop_id in route["stops"]:
                node = db.query(Node).filter(Node.id == stop_id).first()
                if not node:
                    continue

                base_demand = node.capacity * 0.6 * multiplier * weekend_mult

                for hour in range(24):
                    hour_weight = HOUR_WEIGHTS.get(hour, 0.05)

                    if 6 <= hour <= 18:
                        scheduled = 4
                    elif 5 <= hour < 6 or 18 < hour <= 20:
                        scheduled = 2
                    else:
                        scheduled = 1

                    actual = int(scheduled * (0.9 + random.random() * 0.2))

                    passenger_load = int(base_demand * hour_weight * (0.7 + random.random() * 0.6))
                    passenger_load = min(45, passenger_load)

                    random_factor = 0.8 + random.random() * 0.4
                    waiting = int(base_demand * hour_weight * 0.15 * random_factor)
                    wait_time = 5 + waiting * 0.3
                    on_time_rate = 0.85 + random.random() * 0.15

                    timestamp = base_date.replace(hour=hour, minute=0, second=0, microsecond=0)

                    shuttle = ShuttleData(
                        route_id=route["route_id"],
                        stop_node_id=stop_id,
                        timestamp=timestamp,
                        scheduled_departures=scheduled,
                        actual_departures=actual,
                        passenger_load=passenger_load,
                        max_capacity=45,
                        load_rate=round(passenger_load / 45, 4),
                        waiting_passengers=waiting,
                        avg_wait_minutes=round(wait_time, 1),
                        on_time_rate=round(on_time_rate, 4),
                    )
                    db.add(shuttle)
                    total_shuttle += 1

    db.commit()
    print(f"Total shuttle records created: {total_shuttle}")


def main():
    db = SessionLocal()

    try:
        existing_nodes = db.query(Node).count()
        if existing_nodes > 0:
            print("Database already contains data. Skipping seed.")
            return

        print("Starting data seeding for Huangshan Scenic Area...")

        create_nodes(db)

        start_date = datetime.now() - timedelta(days=6)
        start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)

        generate_passenger_flows(db, start_date)
        generate_parking_data(db, start_date)
        generate_shuttle_data(db, start_date)

        print("\nData seeding completed successfully!")
        print(f"Data period: {start_date.strftime('%Y-%m-%d')} to {(start_date + timedelta(days=6)).strftime('%Y-%m-%d')}")

        weather_summary = {}
        for s in WEATHER_SCENARIOS:
            date = (start_date + timedelta(days=s["date_offset"])).strftime("%Y-%m-%d")
            weather_summary[date] = s["weather"]

        print("\nWeather scenarios:")
        for date, weather in weather_summary.items():
            weather_cn = {"sunny": "晴天", "cloudy": "多云", "rainy": "雨天", "foggy": "雾天"}.get(weather, weather)
            print(f"  {date}: {weather_cn}")

    except Exception as e:
        print(f"Error during seeding: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    random.seed(42)
    np.random.seed(42)
    main()
