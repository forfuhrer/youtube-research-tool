# YouTube 影音擷取研究工具 - 專案開發需求 (最終究極版)

## 專案目標
開發一款單機執行的桌面應用程式，專門用於擷取 YouTube 影音供研究使用。需要具備現代化 GUI、支援**多行網址批量下載**、影片縮圖預覽、背景下載進度顯示、隨時中斷下載機制。程式需防止自動下載播放清單，且未來將透過 PyInstaller 打包成 `.exe` 執行檔。

## 技術堆疊
* 開發語言：Python
* 核心下載器：`yt-dlp`
* 影音處理：`FFmpeg` (用於影音合併與音訊轉檔)
* 圖形介面：`customtkinter`
* 圖片處理與網路請求：`Pillow` (`PIL.Image`), `requests`
* 非同步處理：`threading` (背景下載與預覽載入)
* 錯誤追蹤：`logging`

## yt-dlp 全域防呆參數
所有呼叫 `yt-dlp` 的設定字典中，**務必加入**：
* `'noplaylist': True` — 絕對禁止連鎖下載播放清單，只抓取當前單一影片

## 核心功能需求與 yt-dlp 參數設定
1. **多重畫質影片下載 (強制輸出 MP4)：**
   使用 `merge_output_format: 'mp4'`。根據使用者選擇，下載並透過 FFmpeg 合併對應最高畫質與最佳音訊。
   * **1080p:** `'format': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best'`
   * **720p:** `'format': 'bestvideo[height<=720]+bestaudio/best[height<=720]/best'`
   * **480p:** `'format': 'bestvideo[height<=480]+bestaudio/best[height<=480]/best'`
   * **240p:** `'format': 'bestvideo[height<=240]+bestaudio/best[height<=240]/best'`
2. **多重音質音訊擷取 (強制轉換 MP3)：**
   僅下載最佳音訊 (`'format': 'bestaudio/best'`)，並透過 `postprocessors` 的 `FFmpegExtractAudio` 強制轉換格式。
   * **320k:** `preferredquality: '320'`
   * **128k:** `preferredquality: '128'`
3. **錯誤日誌記錄：** 下載或預覽失敗時，將時間與詳細錯誤訊息寫入 `error_log.txt`。

## 介面 (GUI) 規格與佈局 (由上而下)
請使用 `customtkinter` 建立現代化介面，設定為跟隨系統深淺模式 (`System`)。視窗需包含一個具有圓角的 `CTkFrame`，內部元件依序為：
1. **標題：** 顯示「🎥 影音擷取研究工具」。
2. **網址輸入與預覽區：**
   * 提示標籤：「請貼上網址（支援批量下載，一行一個網址）」與「載入預覽」按鈕並排。
   * **多行輸入框：** `CTkTextbox` (高度約 90)，供輸入多行網址，一行一個。
   * **預覽顯示區塊 (Frame)：** 包含 `CTkLabel` 用於顯示**影片縮圖** (使用 `CTkImage`)、**影片標題** (粗體)、以及**影片時長** (格式化為 mm:ss 或 hh:mm:ss)。*批量模式下，僅預覽第一行網址。*
3. **選項設定區 (三個 CTkOptionMenu)：**
   * **下載類型：** ["下載影片", "僅下載音訊"]
   * **畫質 / 音質：** 影片為 2160p/1440p/1080p/720p/480p/240p，音訊為 320k/192k/128k
   * **輸出格式：** 影片為 MP4/MKV/WebM，音訊為 MP3/M4A/WAV
4. **貼心警告標語：** 在選項下方加入一個橘色系的 `CTkLabel`，文字為：「⚠️ 提示：為確保相容性，強制輸出 MP4 可能會觸發重新轉檔，這會耗費較長的時間，請耐心等候。」
5. **狀態文字與進度條：**
   * `CTkLabel` 即時顯示目前狀態（批量時格式為「(x/n) 下載中... xx%」）。
   * `CTkProgressBar` 即時更新當前檔案的下載進度。
6. **操作按鈕區 (並排)：**
   * **開始擷取：** 綠色系 `CTkButton`。
   * **停止擷取：** 紅色系 `CTkButton`，預設為 disabled。

## 進階功能實作細節

### 1. 縮圖與時長預覽功能
* 點擊「載入預覽」時，使用 `threading` 啟動背景執行緒。
* 透過 `yt_dlp.YoutubeDL().extract_info(url, download=False)` 獲取 metadata。
* 取出 `title`、`duration` 與 `thumbnail`。透過 `requests.get()` 與 `io.BytesIO` 下載圖片，並用 `Pillow` 轉換為 `CTkImage` 顯示。
* 批量模式下僅預覽第一行網址。

### 2. 批量下載迴圈與錯誤處理
* 點擊開始時，讀取 `CTkTextbox` 內容，以 `\n` 切割並過濾空白，建立 `url_list`。
* 使用 `for index, url in enumerate(url_list):` 執行下載迴圈。
* 狀態文字格式：「(1/5) 下載中... 45.3%」。
* **錯誤略過：** 若某個網址失敗，寫入 `error_log.txt` 後**繼續執行**下一個。
* 批量結束後顯示成功/失敗統計。

### 3. 雙重停止擷取機制 (Cancel Download)
* 建立類別層級的 `threading.Event()` 作為停止信號。
* 點擊「停止擷取」時觸發信號 (`set()`)。
* **第一重防護 (中斷 yt-dlp)：** 在 `progress_hooks` 中檢查信號，若觸發則拋出例外強制中斷當前下載。
* **第二重防護 (中斷批量迴圈)：** 每個新迴圈開始前檢查 `cancel_event.is_set()`，若觸發立刻 `break` 停止所有後續任務。

## 架構調整與 .exe 打包準備 (重要路徑防呆)
* **單純架構：** 不需實作任何外部套件更新 (如 pip) 功能，確保軟體能獨立離線運行。
* **路徑動態判斷：** 請利用 `getattr(sys, 'frozen', False)` 判斷程式是否處於 PyInstaller 打包狀態。
  * 若是打包狀態，基礎路徑設為 `os.path.dirname(sys.executable)`。
  * 若是開發狀態，基礎路徑設為 `os.path.dirname(os.path.abspath(__file__))`。
* **資料夾與日誌建立：** `downloads` 資料夾與 `error_log.txt` 皆須建立於上述計算出的「基礎路徑」下。
* **FFmpeg 獨立配置：** 在 `yt-dlp` 的設定參數 (`ydl_opts`) 中，透過 `ffmpeg_location` 明確指定 FFmpeg 的路徑為上述的「基礎路徑」。

## 檔案命名規則
* 影片：`%(title)s_{品質變數}.%(ext)s` (例如：`標題_720p.mp4`)
* 音訊：`%(title)s_{品質變數}.%(ext)s` (例如：`標題_128k.mp3`)
