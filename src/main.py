"""ESP32 端：量測濕度、本地判斷太潮／太乾、控制燈號與蜂鳴器，並上傳 MQTT。

判斷邏輯在 monitor.py（與電腦端共用，請一併上傳到板子）。
即使 Wi-Fi 或 Broker 斷線，板子仍會持續量測並告警。
"""
import time
import json
import dht
import network
from machine import Pin, PWM
from umqtt.simple import MQTTClient, MQTTException
from monitor import confirm
import wifi_config as cfg


def get_config(names, default=None):
    """依序找設定檔裡第一個存在的名稱，都沒有就用預設值（相容不同的欄位命名）。"""
    for name in names:
        if hasattr(cfg, name):
            return getattr(cfg, name)
    return default


STUDENT_ID = cfg.STUDENT_ID
BROKER_HOST = get_config(("BROKER_HOST", "BROKER_IP"), "mqtt.clearsky.idv.tw")
BROKER_PORT = get_config(("BROKER_PORT",), 1883)
MQTT_USER = get_config(("MQTT_USER", "BROKER_USER"))
MQTT_PASSWORD = get_config(("MQTT_PASSWORD", "BROKER_PASSWORD"))

BASE = STUDENT_ID + "/aita/esp32"
TOPIC_DATA = BASE + "/dht11"  # 每 5 秒上傳溫濕度（QoS 0：漏一筆下一筆就補上）
PUBLISH_MS = 5000   # 每 5 秒量測一次並上傳
RETRY_MS = 5000     # 斷線後每 5 秒重連一次
# 腳位（依實際接線修改）
DHT_PIN = 4
BUZZER_PIN = 25
TONES = {"wet": 1000, "dry": 1000}  # 太潮高音、太乾低音（Hz）

# 濕度門檻與靜音；電腦端或 Dashboard 可透過 /cmd 修改
settings = {"low": 30.0, "high": 60.0, "mute": False}
status = {"state": "safe"}  # 目前狀態：safe／wet／dry／error
history = []                # 最近的讀數，供「連續 3 筆」判斷使用

sensor = dht.DHT11(Pin(DHT_PIN))
time.sleep(2)  # DHT11 剛通電需要暖機，避免第一次讀取逾時
buzzer = PWM(Pin(BUZZER_PIN))  # 被動蜂鳴器要用 PWM 才會發聲
buzzer.duty(0)


def apply_command(state, mute):
    """太潮或太乾且未靜音時讓蜂鳴器響。回傳是否鳴叫。"""
    alarm = state in ("wet", "dry") and not mute
    if alarm:
        buzzer.freq(TONES[state])
        buzzer.duty(512)  # 50% 占空比
    else:
        buzzer.duty(0)  # 靜音
    return alarm


def on_message(topic, message):
    """收到電腦端設定（上下限、靜音）。格式錯誤時忽略，不讓程式當掉。"""
    try:
        data = json.loads(message)
        low = float(data.get("low", settings["low"]))
        high = float(data.get("high", settings["high"]))
        if not 0 <= low < high <= 100:
            raise ValueError("上下限不合理")
        settings["low"], settings["high"] = low, high
        settings["mute"] = bool(data.get("mute", settings["mute"]))
        apply_command(status["state"], settings["mute"])  # 靜音立即生效
        print("設定更新:", settings)
    except (ValueError, TypeError, AttributeError) as error:
        print("指令格式錯誤:", error)


def read_sensor():
    """讀取溫濕度，失敗時兩個值都是 None。"""
    try:
        sensor.measure()
        return {"t": sensor.temperature(), "h": sensor.humidity()}
    except OSError as error:
        print("讀取失敗:", error)
        return {"t": None, "h": None}


def decide(reading):
    """依最新讀數判斷狀態：讀不到回傳 error，否則連續 3 筆相同才改變。"""
    if reading["h"] is None:
        return "error"
    history.append(reading)
    if len(history) > 10:
        history.pop(0)
    return confirm(history, settings["low"], settings["high"], status["state"])


def connect_wifi(timeout_s=10):
    """連上 Wi-Fi，回傳是否成功。"""
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(cfg.WIFI_SSID, cfg.WIFI_PASSWORD)
        for _ in range(timeout_s):
            if wlan.isconnected():
                break
            time.sleep(1)
    return wlan.isconnected()


def connect_mqtt():
    """設定遺囑訊息、連上 Broker、訂閱設定指令。"""
    client = MQTTClient(
        client_id=STUDENT_ID,
        server=BROKER_HOST,
        port=BROKER_PORT,
        user=MQTT_USER,
        password=MQTT_PASSWORD,
        keepalive=60,
    )
    client.set_last_will(BASE + "/status", "offline", retain=True, qos=1)
    client.set_callback(on_message)
    client.connect()
    # 訂閱與狀態通知失敗（例如 Broker 限制 Topic）不能影響資料上傳
    try:
        client.subscribe(BASE + "/cmd", qos=1)
        client.publish(BASE + "/status", "online", retain=True, qos=1)
    except (OSError, MQTTException) as error:
        print("無法訂閱設定或發布狀態，仍會上傳資料:", error)
    return client


def try_connect():
    """嘗試連線，成功回傳 client，失敗回傳 None（不影響本地告警）。"""
    try:
        if not connect_wifi():
            raise OSError("Wi-Fi 未連線")
        client = connect_mqtt()
        print("已連上 Broker")
        return client
    except (OSError, MQTTException) as error:
        print("連線失敗，稍後重試:", error)
        return None


def drop(client):
    """關閉舊連線，回傳 None 表示需要重連。"""
    try:
        client.disconnect()
    except (OSError, MQTTException):
        pass
    return None


def main():
    """主迴圈：本地量測與告警不依賴網路；網路斷線時自動重連。"""
    client = None
    last_read = time.ticks_ms() - PUBLISH_MS
    last_try = time.ticks_ms() - RETRY_MS
    while True:
        now = time.ticks_ms()
        if client is None and time.ticks_diff(now, last_try) >= RETRY_MS:
            last_try = now
            client = try_connect()
        if time.ticks_diff(now, last_read) >= PUBLISH_MS:
            last_read = now
            reading = read_sensor()
            status["state"] = decide(reading)
            apply_command(status["state"], settings["mute"])
            payload = {"sid": STUDENT_ID, "temp": reading["t"], "hum": reading["h"], "state": status["state"]}
            print(payload)
            if client is not None:
                try:
                    client.publish(TOPIC_DATA, json.dumps(payload))
                except (OSError, MQTTException) as error:
                    print("發布失敗:", error)
                    client = drop(client)
        if client is not None:
            try:
                client.check_msg()
            except (OSError, MQTTException) as error:
                print("接收失敗:", error)
                client = drop(client)
        time.sleep_ms(100)


if __name__ == "__main__":
    main()
