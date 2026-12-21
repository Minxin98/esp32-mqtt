import time
import json
import dht
import network
from machine import Pin, PWM
from umqtt.simple import MQTTClient, MQTTException
from monitor import confirm
import wifi_config as cfg


def get_config(names, default=None):
 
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
TOPIC_DATA = BASE + "/dht11"  
PUBLISH_MS = 5000   
RETRY_MS = 5000    

DHT_PIN = 4
BUZZER_PIN = 25
LED_PINS = {"wet": 26, "dry": 27, "safe": 33}
TONES = {"wet": 1000, "dry": 600}  


settings = {"low": 30.0, "high": 50.0, "mute": False}
status = {"state": "safe"}  
history = []               

sensor = dht.DHT11(Pin(DHT_PIN))
time.sleep(2)  
buzzer = PWM(Pin(BUZZER_PIN))  
buzzer.duty(0)
leds = {name: Pin(pin, Pin.OUT) for name, pin in LED_PINS.items()}


def apply_command(state, mute):
   
    for name, led in leds.items():
        led.value(1 if name == state else 0)
    alarm = state in ("wet", "dry") and not mute
    if alarm:
        buzzer.freq(TONES[state])
        buzzer.duty(512)  
    else:
        buzzer.duty(0)  
    return alarm


def on_message(topic, message):
   
    try:
        data = json.loads(message)
        low = float(data.get("low", settings["low"]))
        high = float(data.get("high", settings["high"]))
        if not 0 <= low < high <= 100:
            raise ValueError("上下限不合理")
        settings["low"], settings["high"] = low, high
        settings["mute"] = bool(data.get("mute", settings["mute"]))
        apply_command(status["state"], settings["mute"]) 
        print("設定更新:", settings)
    except (ValueError, TypeError, AttributeError) as error:
        print("指令格式錯誤:", error)


def read_sensor():
   
    try:
        sensor.measure()
        return {"t": sensor.temperature(), "h": sensor.humidity()}
    except OSError as error:
        print("讀取失敗:", error)
        return {"t": None, "h": None}


def decide(reading):
    
    if reading["h"] is None:
        return "error"
    history.append(reading)
    if len(history) > 10:
        history.pop(0)
    return confirm(history, settings["low"], settings["high"], status["state"])


def connect_wifi(timeout_s=10):
    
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
    
    try:
        client.subscribe(BASE + "/cmd", qos=1)
        client.publish(BASE + "/status", "online", retain=True, qos=1)
    except (OSError, MQTTException) as error:
        print("無法訂閱設定或發布狀態，仍會上傳資料:", error)
    return client


def try_connect():
   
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
    
    try:
        client.disconnect()
    except (OSError, MQTTException):
        pass
    return None


def main():
   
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