# MQTT Topic 規劃表（D1546720 換成你的學號）

| Topic（前綴 D1546720/aita/esp32） | 方向 | Payload | QoS | Retain | 說明 |
|---|---|---|---|---|---|
| /dht11 | ESP32 → Python、Node-RED | {"sid":"D1546720","temp":26,"hum":72,"state":"wet"} | 0 | 否 | 每 5 秒；狀態由 ESP32 判斷 |
| /cmd | Python → ESP32 | {"low":30,"high":50,"mute":false} | 1 | 是 | 門檻與靜音設定；重連立即取得 |
| /state | Python → Dashboard | {"state":"wet","mute":false,"low":30,"high":50} | 1 | 是 | 顯示狀態 |
| /ctrl | Dashboard → Python | {"mute":true} / {"high":70} | 1 | 否 | 避免舊操作重播 |
| /status | ESP32（含 LWT）→ Dashboard | online / offline | 1 | 是 | 離線偵測 |

- 溫濕度 QoS 0：每 5 秒更新，漏一筆下一筆就補上，不需要重送；設定指令與狀態 QoS 1：門檻與靜音不可遺失，重複收到不影響結果。
- 斷線處理：ESP32 仍在本地判斷與告警，並每 5 秒重連；Broker 由 LWT 發布 offline；Python 啟動時以遞迴退避重試。
- 感測失敗：送出 null，電腦端標記 error，不觸發蜂鳴器。
