from geopy.distance import geodesic

def distance_meters(lat1, lng1, lat2, lng2) -> float:
    if None in (lat1, lng1, lat2, lng2):
        return None
    return geodesic((lat1, lng1), (lat2, lng2)).meters