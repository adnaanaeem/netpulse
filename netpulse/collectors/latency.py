from concurrent.futures import ThreadPoolExecutor

from . import netinfo

# AWS regional endpoints answer from a fixed place, so TCP connect time ~ round trip to that city.
# Approximate: it measures a cloud data centre, not the city itself.
CITIES = {  # name: (aws region, lat, lon)
    "London": ("eu-west-2", 51.5, -0.1), "Oregon": ("us-west-2", 45.8, -119.7), "Virginia": ("us-east-1", 38.9, -77.4),
    "Tokyo": ("ap-northeast-1", 35.7, 139.7), "Mumbai": ("ap-south-1", 19.1, 72.9), "UAE": ("me-central-1", 25.2, 55.3),
    "Singapore": ("ap-southeast-1", 1.35, 103.8), "São Paulo": ("sa-east-1", -23.5, -46.6),
    "Cape Town": ("af-south-1", -33.9, 18.4), "Sydney": ("ap-southeast-2", -33.9, 151.2),
}


def measure() -> list[dict]:
    def one(item):
        name, (region, lat, lon) = item
        ms = netinfo.tcp_ms(f"ec2.{region}.amazonaws.com", 443, 3.0)
        return {"city": name, "lat": lat, "lon": lon, "ms": ms}
    with ThreadPoolExecutor(10) as ex:
        return list(ex.map(one, CITIES.items()))
