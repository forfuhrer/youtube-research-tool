# YouTube 影音擷取研究工具 - 專案開發需求 (研究級音質強化版)

## 專案目標
開發一款單機執行的桌面應用程式，專門用於擷取 YouTube 影音供研究使用。需要具備現代化 GUI、支援**多行網址批量下載**、影片縮圖預覽、背景下載進度顯示、隨時中斷下載機制。程式需防止自動下載播放清單，提供多畫質影片選項，以及包含 **WAV 無損格式**在內的專業音訊擷取功能。未來將透過 PyInstaller 打包成 `.exe` 執行檔。

## 技術堆疊
* 語言：Python
* 核心：`yt-dlp`
* 影音處理：`FFmpeg`
* 介面：`customtkinter`
* 圖片處理：`Pillow` (`PIL.Image`), `requests`
* 非同步：`threading` (背景下載與預覽載入)

## yt-dlp 全域防呆參數
所有呼叫 `yt-dlp` 的設定字典中，**務必加入**：
* `'noplaylist': True` — 絕對禁止連鎖下載播放清單，只抓取當前單一影片

## 品質與格式設定

### 影片下載 (強制輸出 MP4)
使用 `'merge_output_format': 'mp4'`。
* **1080p:** `'format': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best'`
* **720p:** `'format': 'bestvideo[height<=720]+bestaudio/best[height<=720]/best'`
* **480p:** `'format': 'bestvideo[height<=480]+bestaudio/best[height<=480]/best'`
* **240p:** `'format': 'bestvideo[height<=240]+bestaudio/best[height<=240]/best'`

### 音訊下載 (研究級品質)
使用 `'format': 'bestaudio/best'`，透過 `FFmpegExtractAudio` 進行格式轉換：

| 選項顯示名稱 | codec | bitrate | 檔名後綴 |
|------------|-------|---------|---------|
| WAV (無損音質) | wav | 不設定 | WAV |
| 320k (MP3) | mp3 | 320 | 320k |
| 128k (MP3) | mp3 | 128 | 128k |

WAV 為無損格式，不設定 `preferredquality`，以保留原始無損波形。

## 介面 (GUI) 規格與佈局 (由上而下)
請使用 `customtkinter` 建立視窗，設定 `System` 主題模式，內部包含圓角 `CTkFrame`，元件依序為：
1. **標題：** 「🎥 影音擷取研究工具」
2. **網址輸入與預覽區：**
   * 提示標籤：「請貼上網址（支援批量下載，一行一個網址）」與「載入預覽」按鈕並排。
   * **多行輸入框：** `CTkTextbox`（高度約 90），供輸入多行網址，一行一個。
   * **預覽顯示區塊：** 縮圖（`CTkImage`）、影片標題（粗體）、時長（mm:ss 或 hh:mm:ss）。批量模式下僅預覽第一行網址。
3. **選項設定區（兩個連動 CTkOptionMenu）：**
   * **下載類型：** ["下載影片 (MP4)", "僅下載音訊"]
   * **品質選擇：**
     * 影片模式：["1080p", "720p", "480p", "240p"]
     * 音訊模式：["WAV (無損音質)", "320k (MP3)", "128k (MP3)"]
4. **警告標語：** 橘色系 `CTkLabel`：「⚠️ 提示：為確保相容性，強制輸出 MP4 或轉換無損 WAV 可能會耗費較長的時間，請耐心等候。」
5. **狀態文字與進度條：**
   * `CTkLabel` 即時顯示狀態（批量格式：`(x/n) 下載中... xx%`）。
   * `CTkProgressBar` 即時更新當前檔案下載進度。
6. **操作按鈕區（並排）：**
   * **開始擷取：** 綠色系 `CTkButton`。
   * **停止擷取：** 紅色系 `CTkButton`，預設為 disabled。

## 進階邏輯實作

### 1. 批量下載迴圈與錯誤處理
* 讀取 `CTkTextbox` 內容，以 `\n` 切割並過濾空白，建立 `url_list`。
* 使用 `for index, url in enumerate(url_list):` 執行下載迴圈。
* **錯誤略過：** 若某個網址失敗，寫入 `error_log.txt` 後繼續執行下一個。
* 批量結束後顯示成功/失敗統計。

### 2. 雙重停止擷取機制
* 建立 `threading.Event()` 作為停止信號。
* **第一重（中斷 yt-dlp）：** 在 `progress_hooks` 中檢查信號，若觸發則拋出例外。
* **第二重（中斷批量迴圈）：** 每個新 URL 開始前檢查信號，若觸發立刻 `break`。

## 架構調整與打包防呆
* `getattr(sys, 'frozen', False)` 判斷打包狀態，決定基礎路徑。
* `downloads/` 與 `error_log.txt` 建立於基礎路徑下。
* `'ffmpeg_location': BASE_DIR` 確保 `ffmpeg.exe` 與主程式同目錄即可運行。

## 檔案命名規則
* 影片：`%(title)s_1080p.mp4`（後綴為畫質名稱）
* 音訊 WAV：`%(title)s_WAV.wav`
* 音訊 MP3：`%(title)s_320k.mp3` / `%(title)s_128k.mp3`
