"""電腦端主程式：接收 ESP32 的讀數與狀態、存檔、統計，並把門檻設定送給 ESP32。"""
import getpass
import json
import os
from datetime import datetime

import paho.mqtt.client as mqtt

from network import connect_with_retry
from storage import daily_stats, save_reading

VALID_STATES = ("safe", "wet", "dry", "error")


def ask_number(prompt, default, minimum, maximum):
    """詢問數值直到合法；直接按 Enter 使用預設值。"""
    while True:
        text = input(f"{prompt}（{minimum}-{maximum}，預設 {default}）：").strip()
        if not text:
            return default
        try:
            value = float(text)
        except ValueError:
            print("請輸入數字")
            continue
        if minimum <= value <= maximum:
            return value
        print("超出範圍")


def parse_reading(payload):
    """解析 ESP32 資料；格式或型別錯誤回傳 None。"""
    try:
        data = json.loads(payload)
        temperature, humidity, state = data["temp"], data["hum"], data["state"]
        for value in (temperature, humidity):
            if value is not None and not isinstance(value, (int, float)):
                return None
        if state not in VALID_STATES:
            return None
        return {"t": temperature, "h": humidity, "state": state}
    except (ValueError, KeyError, TypeError):
        return None


def publish_settings(client, app):
    """把上下限與靜音設定送給 ESP32（retain，ESP32 重連後會自動取得）。"""
    settings = {"low": app["low"], "high": app["high"], "mute": app["mute"]}
    client.publish(app["base"] + "/cmd", json.dumps(settings), qos=1, retain=True)


def publish_state(client, app):
    """把目前狀態與門檻送給 Dashboard 顯示。"""
    info = {"state": app["state"], "mute": app["mute"], "low": app["low"], "high": app["high"]}
    client.publish(app["base"] + "/state", json.dumps(info), qos=1, retain=True)


def handle_reading(client, app, payload):
    """處理一筆 ESP32 上傳的資料：存檔、統計、更新 Dashboard。"""
    reading = parse_reading(payload)
    if reading is None:
        print("忽略格式錯誤的資料")
        return
    app["state"] = reading["state"]
    if reading["h"] is None:
        print("讀取失敗")
    else:
        print(f"[{app['student_id']}] 溫度 {reading['t']:.1f}°C  濕度 {reading['h']:.1f}%  狀態 {app['state']}")
    now = datetime.now().isoformat(sep=" ", timespec="seconds")
    save_reading({"time": now, **reading})
    stats = daily_stats()
    if stats:
        print(f"今日濕度 最低 {stats['min']:.1f} 最高 {stats['max']:.1f} 平均 {stats['avg']:.1f}")
    publish_state(client, app)


def handle_control(client, app, payload):
    """處理 Dashboard 指令：靜音、調整上下限，並轉送給 ESP32。"""
    try:
        data = json.loads(payload)
        low = float(data.get("low", app["low"]))
        high = float(data.get("high", app["high"]))
        if not 0 <= low < high <= 100:
            print("上下限不合理，忽略")
            return
        app["low"], app["high"] = low, high
        app["mute"] = bool(data.get("mute", app["mute"]))
    except (ValueError, TypeError, AttributeError):
        print("忽略格式錯誤的控制指令")
        return
    publish_settings(client, app)
    publish_state(client, app)


def on_connect(client, app, flags, reason_code, properties):
    """連上（含重連）後重新訂閱，並把設定送給 ESP32。"""
    print("Broker 連線結果：", reason_code)
    if reason_code.is_failure:
        print("連線被拒絕，請檢查帳號密碼")
        client.disconnect()
        return
    client.subscribe([(app["base"] + "/dht11", 1), (app["base"] + "/ctrl", 1)])
    publish_settings(client, app)
    publish_state(client, app)


def on_message(client, app, message):
    """依 Topic 分派訊息。"""
    if message.topic.endswith("/dht11"):
        handle_reading(client, app, message.payload)
    else:
        handle_control(client, app, message.payload)


def main():
    """CLI 設定後開始監控。"""
    student_id = input("學號：").strip() or "D1546720"
    host = input("Broker 位址（預設 mqtt.clearsky.idv.tw）：").strip() or "mqtt.clearsky.idv.tw"
    # 帳密不寫進程式：可用環境變數 MQTT_USER／MQTT_PASS，或在這裡輸入
    user = input("Broker 帳號（無需帳號請直接按 Enter）：").strip() or os.environ.get("MQTT_USER", "")
    password = ""
    if user:
        password = os.environ.get("MQTT_PASS") or getpass.getpass("Broker 密碼（輸入時不會顯示）：")
    low = ask_number("濕度下限 %", 30, 0, 90)
    high = ask_number("濕度上限 %", 50, low + 8, 100)
    app = {"base": f"{student_id}/aita/esp32", "low": low, "high": high,
           "mute": False, "state": "safe", "student_id": student_id}
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, userdata=app)
    if user:
        client.username_pw_set(user, password)
    client.on_connect = on_connect
    client.on_message = on_message
    if not connect_with_retry(client, host):
        print("無法連上 Broker，請確認網路與位址")
        return
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        client.disconnect()
        print("已結束")


if __name__ == "__main__":
    main()
