"""MQTT 連線工具。"""
import time


def connect_with_retry(client, host, port=1883, attempt=1, max_attempts=5, sleep=time.sleep):
    """遞迴重試連線，等待時間倍增（1、2、4、8 秒）。

    終止條件：連線成功回傳 True；嘗試次數達 max_attempts 回傳 False。
    """
    try:
        client.connect(host, port, keepalive=30)
        return True
    except OSError as error:
        print(f"第 {attempt} 次連線失敗：{error}")
        if attempt >= max_attempts:
            return False
        sleep(2 ** (attempt - 1))
        return connect_with_retry(client, host, port, attempt + 1, max_attempts, sleep)
