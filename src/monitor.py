HIGH_MARGIN = 5  
LOW_MARGIN = 2   


def classify(humidity, low, high, previous="safe"):
    
    if humidity is None:
        return "error"
    if humidity > high:
        return "wet"
    if humidity < low:
        return "dry"
    if previous == "wet" and humidity >= high - HIGH_MARGIN:
        return "wet"
    if previous == "dry" and humidity <= low + LOW_MARGIN:
        return "dry"
    return "safe"


def confirm(history, low, high, previous, count=3):
    
    recent = history[-count:]
    if len(recent) < count:
        return previous
    states = [classify(item["h"], low, high, previous) for item in recent]
    if all(state == states[0] for state in states):
        return states[0]
    return previous