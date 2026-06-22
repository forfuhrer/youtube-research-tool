# YouTube 影音擷取研究工具

單機桌面應用程式，用於擷取 YouTube 影音供研究使用。

## 環境需求

- Python 3.9+
- FFmpeg（需自行下載）

## 安裝相依套件

```bash
pip install -r requirements.txt
```

## 執行方式

```bash
python main.py
```

## FFmpeg 設定

請至 [https://ffmpeg.org/download.html](https://ffmpeg.org/download.html) 下載 FFmpeg，
並將 `ffmpeg.exe` 放置於與 `main.py`（或打包後的 `.exe`）**相同目錄**下。

## 支援的下載格式

| 類型 | 品質選項 |
|------|---------|
| 影片 (MP4) | 1080p / 720p / 480p / 240p |
| 音訊 (MP3) | 320k / 128k |

## 下載輸出

- 輸出資料夾：`downloads/`（自動建立於程式所在目錄）
- 錯誤日誌：`error_log.txt`（下載失敗時自動建立）

## 打包為 .exe（PyInstaller）

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "影音擷取研究工具" main.py
```

打包完成後，將 `ffmpeg.exe` 放置於 `dist/` 資料夾內與 `.exe` 同層即可。
