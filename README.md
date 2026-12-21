# 宿舍樂器濕度守護器
濕度過高或過低時，用燈號、蜂鳴器和 Dashboard 提醒，保護木質樂器。

## 使用者故事
身為住宿的吉他手，我希望房間濕度持續過高或過低時收到通知，因為琴身可能變形、開裂，琴弦容易生鏽。

## 判斷規則（在 ESP32 本地執行；連續 3 筆、約 15 秒才改變狀態）
- 太潮：高於 50%，降到 45% 以下解除
- 太乾：低於 30%，升到 32% 以上解除
- 數值為一般參考，可在電腦端啟動時或 Dashboard 調整
- 即使 Wi-Fi 或 Broker 斷線，板子仍會自己判斷並告警

## 硬體清單與接線
| 元件 | 腳位 | ESP32 | 電壓 | 備註 |
|---|---|---|---|---|
| DHT11 | VCC / DATA / GND | 3V3 / GPIO4 / GND | 3.3V | 三腳模組已含上拉電阻；四腳裸元件需外加 10kΩ |
| 無源蜂鳴器 MH-FMD | VCC / I/O / GND | 3V3 / GPIO25 / GND | 3.3V | 被動式，用 PWM 發聲 |
| 紅 LED | 正極經 220Ω | GPIO26 | 3.3V | 太潮 |
| 黃 LED | 正極經 220Ω | GPIO27 | 3.3V | 太乾 |
| 綠 LED | 正極經 220Ω | GPIO33 | 3.3V | 安全 |

LED 負極接 GND。另需麵包板、杜邦線、USB 線、行動電源。

## 系統架構
ESP32 讀取 DHT11 → 本地判斷並控制 LED／蜂鳴器 → 透過 MQTT 上傳；電腦端 Python 訂閱資料、存 CSV、統計並回送設定；Node-RED Dashboard 顯示圖表與儀表。

![系統架構](docs/architecture.png)

## 爆炸圖

![爆炸圖](docs/exploded_view.png)

## MQTT Topic（Topic 表）
見 [docs/topics.md](docs/topics.md)

## 安裝與執行
1. **Broker：** 使用課程提供的 `mqtt.clearsky.idv.tw:1883`（需帳號密碼，向課程取得）。帳密只放在自己的設定檔，不要上傳 GitHub。
2. ESP32 刷入 MicroPython。複製 `esp32/wifi_config.example.py` 為 `wifi_config.py`，填入 Wi-Fi 與 Broker 帳密。把 `esp32/main.py`、`wifi_config.py` 和 `src/monitor.py` 三個檔案存到板子（`monitor.py` 是判斷邏輯，電腦端測試與板子共用）。
3. MQTT 套件：Thonny「工具 → 管理套件」安裝 `micropython-umqtt.simple`。
4. `uv sync`，再 `uv run src/main.py`（依提示輸入 Broker 帳密；密碼輸入時不會顯示）。測試：`uv run tests/test_logic.py`
5. Node-RED 安裝 `node-red-dashboard`（調色盤管理 → 安裝），匯入 `node-red/flow.json`。雙擊 MQTT 節點的 Broker 設定，到 Security 分頁填入帳號密碼，再 Deploy。
6. 開啟 http://localhost:1880/ui

> 也可以自己架 Mosquitto：`listener 1883 0.0.0.0`、`allow_anonymous true`，並放行防火牆 1883，Broker 位址改填電腦區網 IP。

## 已知問題與未來工作
- ESP32 重開機後，門檻會先回到程式內的預設值，連上 Broker 後由電腦端的 retained 設定自動更新。
- 課程 Broker 為多人共用，MQTT 未加密（Port 1883），Topic 以學號區隔。
- DHT11 精度有限（濕度 ±5%RH），僅作參考；接線與腳位不符時會讀取逾時（ETIMEDOUT）。
- 未來：手機推播、多房間監測、改用 DHT22 / SHT31。

## 參考資料與 AI 使用聲明
- MicroPython、Eclipse Paho、Node-RED、FlowFuse Dashboard 官方文件
- 使用 Claude（AI）產生程式、flow、圖表與文件初稿。我自己修改與驗證的部分：（請填寫實際內容，例如：自行接線、修正腳位與檔名錯誤、實測 T1–T6、調整門檻）
