# YouTube 影音擷取研究工具 - 專案開發需求 (最終整合版)

## 專案目標
開發一款單機執行的桌面應用程式，專門用於擷取 YouTube 影音供研究使用。需要具備現代化的圖形使用者介面 (GUI)、支援背景下載進度顯示，並提供多種畫質與音質選項供使用者自由切換。程式未來將透過 PyInstaller 打包成獨立的 `.exe` 執行檔。

## 技術堆疊
* 開發語言：Python
* 核心下載器：`yt-dlp`
* 影音處理：`FFmpeg` (用於影音合併與音訊轉檔)
* 圖形介面：`customtkinter`
* 非同步處理：`threading`
* 錯誤追蹤：`logging`

## 核心功能需求與 `yt-dlp` 參數設定
1. **多重畫質影片下載 (MP4)：** 根據使用者選擇，下載並透過 FFmpeg 合併對應最高畫質與最佳音訊。
   * **1080p:** `format: 'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best'`
   * **720p:** `format: 'bestvideo[height<=720]+bestaudio/best[height<=720]/best'`
   * **480p:** `format: 'bestvideo[height<=480]+bestaudio/best[height<=480]/best'`
   * **240p:** `format: 'bestvideo[height<=240]+bestaudio/best[height<=240]/best'`
2. **多重音質音訊擷取 (MP3)：** 僅下載最佳音訊，並透過 FFmpeg 後置處理 (`FFmpegExtractAudio`) 強制轉換為指定位元率。
   * **320k:** `preferredquality: '320'`
   * **128k:** `preferredquality: '128'`
3. **錯誤日誌記錄：** 下載失敗需將詳細錯誤訊息寫入 `error_log.txt`。
4. **背景執行防卡頓：** 必須使用 `threading` 啟動背景執行緒執行下載，鎖定下載按鈕防止重複點擊。

## 介面 (GUI) 規格與佈局
請使用 `customtkinter` 建立現代化介面，設定為跟隨系統深淺模式 (`System`)。
視窗內需包含一個具有圓角的 `CTkFrame`，內部元件由上而下依序為：
* **標題：** 顯示「🎥 影音擷取研究工具」
* **網址輸入框：** `CTkEntry`，帶有佔位文字 (Placeholder)「請在此貼上 YouTube 影片網址...」。
* **類型選擇區 (下拉選單)：** 提供兩個 `CTkOptionMenu`：
  1. **下載類型：** 選項為 ["下載影片 (MP4)", "僅下載音訊 (MP3)"]
  2. **品質選擇：** * 若類型為影片，選項動態更新為 ["1080p", "720p", "480p", "240p"]
     * 若類型為音訊，選項動態更新為 ["320k", "128k"]
* **狀態文字：** `CTkLabel`，用於即時顯示目前狀態，並根據不同狀態變換文字顏色。
* **進度條：** `CTkProgressBar`，預設為 0%。需透過 `yt-dlp` 的 `progress_hooks` 即時擷取並以 Thread-safe 方式更新百分比。
* **下載按鈕：** `CTkButton`，文字為「開始擷取」。

## 架構調整與 .exe 打包準備 (重要路徑防呆)
* **單純架構：** 不需實作任何外部套件更新 (如 pip) 功能，確保軟體能獨立離線運行。
* **路徑動態判斷：** 請利用 `getattr(sys, 'frozen', False)` 判斷程式是否處於 PyInstaller 打包狀態。
  * 若是打包狀態，基礎路徑設為 `os.path.dirname(sys.executable)`。
  * 若是開發狀態，基礎路徑設為 `os.path.dirname(os.path.abspath(__file__))`。
* **資料夾與日誌建立：** `downloads` 資料夾與 `error_log.txt` 皆須建立於上述計算出的「基礎路徑」下。
* **FFmpeg 獨立配置：** 請在 `yt-dlp` 的設定參數 (`ydl_opts`) 中，透過 `ffmpeg_location` 明確指定 FFmpeg 的路徑為上述的「基礎路徑」，以便使用者只要將 `ffmpeg.exe` 放在主程式 (.exe) 旁邊即可順利執行影音合併與轉換。

## 檔案命名規則
* 影片：`%(title)s_{品質變數}.%(ext)s` (例如：`標題_720p.mp4`)
* 音訊：`%(title)s_{品質變數}.%(ext)s` (例如：`標題_128k.mp3`)
