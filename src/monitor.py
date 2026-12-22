"""濕度判斷邏輯（不依賴硬體與網路，方便測試）。"""

HIGH_MARGIN = 5  # 太潮後要降到 high-5 以下才解除
LOW_MARGIN = 2   # 太乾後要升到 low+2 以上才解除


def classify(humidity, low, high, previous="safe"):
    """依濕度回傳 'wet'、'dry'、'safe'；讀不到回傳 'error'。"""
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
    """連續 count 筆判斷相同才改變狀態，避免瞬間變化誤報。"""
    recent = history[-count:]
    if len(recent) < count:
        return previous
    states = [classify(item["h"], low, high, previous) for item in recent]
    if all(state == states[0] for state in states):
        return states[0]
    return previous
