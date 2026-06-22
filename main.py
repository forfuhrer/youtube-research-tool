import os
import sys
import logging
import threading
import customtkinter as ctk
import yt_dlp

# ---------------------------------------------------------------------------
# 路徑防呆：判斷是否為 PyInstaller 打包狀態
# ---------------------------------------------------------------------------
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DOWNLOAD_DIR = os.path.join(BASE_DIR, 'downloads')
LOG_FILE = os.path.join(BASE_DIR, 'error_log.txt')

os.makedirs(DOWNLOAD_DIR, exist_ok=True)

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.ERROR,
    format='%(asctime)s [%(levelname)s] %(message)s',
    encoding='utf-8',
)

# ---------------------------------------------------------------------------
# 格式對應表
# ---------------------------------------------------------------------------
VIDEO_FORMATS = {
    '2160p': 'bestvideo[height<=2160]+bestaudio/best[height<=2160]/best',
    '1440p': 'bestvideo[height<=1440]+bestaudio/best[height<=1440]/best',
    '1080p': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best',
    '720p':  'bestvideo[height<=720]+bestaudio/best[height<=720]/best',
    '480p':  'bestvideo[height<=480]+bestaudio/best[height<=480]/best',
    '240p':  'bestvideo[height<=240]+bestaudio/best[height<=240]/best',
}

TYPE_VIDEO = '下載影片'
TYPE_AUDIO = '僅下載音訊'

VIDEO_QUALITY_OPTIONS = ['2160p', '1440p', '1080p', '720p', '480p', '240p']
AUDIO_QUALITY_OPTIONS = ['320k', '192k', '128k']

VIDEO_FORMAT_OPTIONS = ['MP4', 'MKV', 'WebM']
AUDIO_FORMAT_OPTIONS = ['MP3', 'M4A', 'WAV']

# 音訊格式對應 FFmpeg codec 名稱
AUDIO_CODEC_MAP = {
    'MP3': 'mp3',
    'M4A': 'm4a',
    'WAV': 'wav',
}


# ---------------------------------------------------------------------------
# 主應用程式類別
# ---------------------------------------------------------------------------
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title('YouTube 影音擷取研究工具')
        self.geometry('660x500')
        self.resizable(False, False)

        ctk.set_appearance_mode('System')
        ctk.set_default_color_theme('blue')

        self._build_ui()

    # ------------------------------------------------------------------
    # 建構 UI
    # ------------------------------------------------------------------
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        frame = ctk.CTkFrame(self, corner_radius=16)
        frame.grid(row=0, column=0, padx=24, pady=24, sticky='nsew')
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_columnconfigure(1, weight=1)
        frame.grid_columnconfigure(2, weight=1)

        # 標題
        ctk.CTkLabel(
            frame,
            text='🎥 影音擷取研究工具',
            font=ctk.CTkFont(size=22, weight='bold'),
        ).grid(row=0, column=0, columnspan=3, pady=(24, 16))

        # 網址輸入框
        self.url_entry = ctk.CTkEntry(
            frame,
            placeholder_text='請在此貼上 YouTube 影片網址...',
            height=40,
            font=ctk.CTkFont(size=13),
        )
        self.url_entry.grid(row=1, column=0, columnspan=3, padx=20, pady=(0, 14), sticky='ew')

        # ── 欄位標題列 ──
        ctk.CTkLabel(frame, text='下載類型', font=ctk.CTkFont(size=13)).grid(
            row=2, column=0, padx=(20, 4), pady=(0, 4), sticky='w')
        ctk.CTkLabel(frame, text='畫質 / 音質', font=ctk.CTkFont(size=13)).grid(
            row=2, column=1, padx=4, pady=(0, 4), sticky='w')
        ctk.CTkLabel(frame, text='輸出格式', font=ctk.CTkFont(size=13)).grid(
            row=2, column=2, padx=(4, 20), pady=(0, 4), sticky='w')

        # ── 下拉選單列 ──
        self.type_var = ctk.StringVar(value=TYPE_VIDEO)
        self.type_menu = ctk.CTkOptionMenu(
            frame,
            values=[TYPE_VIDEO, TYPE_AUDIO],
            variable=self.type_var,
            command=self._on_type_change,
            height=36,
            font=ctk.CTkFont(size=13),
        )
        self.type_menu.grid(row=3, column=0, padx=(20, 4), pady=(0, 14), sticky='ew')

        self.quality_var = ctk.StringVar(value=VIDEO_QUALITY_OPTIONS[2])  # 預設 1080p
        self.quality_menu = ctk.CTkOptionMenu(
            frame,
            values=VIDEO_QUALITY_OPTIONS,
            variable=self.quality_var,
            height=36,
            font=ctk.CTkFont(size=13),
        )
        self.quality_menu.grid(row=3, column=1, padx=4, pady=(0, 14), sticky='ew')

        self.fmt_var = ctk.StringVar(value=VIDEO_FORMAT_OPTIONS[0])  # 預設 MP4
        self.fmt_menu = ctk.CTkOptionMenu(
            frame,
            values=VIDEO_FORMAT_OPTIONS,
            variable=self.fmt_var,
            height=36,
            font=ctk.CTkFont(size=13),
        )
        self.fmt_menu.grid(row=3, column=2, padx=(4, 20), pady=(0, 14), sticky='ew')

        # 狀態標籤
        self.status_label = ctk.CTkLabel(
            frame,
            text='準備就緒',
            font=ctk.CTkFont(size=13),
            text_color='gray',
        )
        self.status_label.grid(row=4, column=0, columnspan=3, padx=20, pady=(0, 8))

        # 進度條
        self.progress_bar = ctk.CTkProgressBar(frame, height=14)
        self.progress_bar.set(0)
        self.progress_bar.grid(row=5, column=0, columnspan=3, padx=20, pady=(0, 16), sticky='ew')

        # 下載按鈕
        self.download_btn = ctk.CTkButton(
            frame,
            text='開始擷取',
            height=44,
            font=ctk.CTkFont(size=15, weight='bold'),
            command=self._start_download,
        )
        self.download_btn.grid(row=6, column=0, columnspan=3, padx=20, pady=(0, 24), sticky='ew')

    # ------------------------------------------------------------------
    # 類型切換：動態更新畫質與格式選單
    # ------------------------------------------------------------------
    def _on_type_change(self, choice: str):
        if choice == TYPE_VIDEO:
            quality_opts = VIDEO_QUALITY_OPTIONS
            fmt_opts = VIDEO_FORMAT_OPTIONS
            default_quality = VIDEO_QUALITY_OPTIONS[2]   # 1080p
        else:
            quality_opts = AUDIO_QUALITY_OPTIONS
            fmt_opts = AUDIO_FORMAT_OPTIONS
            default_quality = AUDIO_QUALITY_OPTIONS[0]  # 320k

        self.quality_menu.configure(values=quality_opts)
        self.quality_var.set(default_quality)
        self.fmt_menu.configure(values=fmt_opts)
        self.fmt_var.set(fmt_opts[0])

    # ------------------------------------------------------------------
    # Thread-safe UI 更新
    # ------------------------------------------------------------------
    def _set_status(self, text: str, color: str = 'gray'):
        self.after(0, lambda: self.status_label.configure(text=text, text_color=color))

    def _set_progress(self, value: float):
        self.after(0, lambda: self.progress_bar.set(value))

    def _set_btn_state(self, enabled: bool):
        state = 'normal' if enabled else 'disabled'
        self.after(0, lambda: self.download_btn.configure(state=state))

    # ------------------------------------------------------------------
    # 進度回呼（yt-dlp 從下載執行緒呼叫）
    # ------------------------------------------------------------------
    def _progress_hook(self, d: dict):
        status = d.get('status')
        if status == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate')
            downloaded = d.get('downloaded_bytes', 0)
            if total and total > 0:
                pct = downloaded / total
                self._set_progress(pct)
                self._set_status(f'下載中... {pct * 100:.1f}%', color='#1E90FF')
        elif status == 'finished':
            self._set_progress(1.0)
            self._set_status('後置處理中（FFmpeg 合併/轉換）...', color='#FFA500')

    # ------------------------------------------------------------------
    # 下載邏輯（背景執行緒）
    # ------------------------------------------------------------------
    def _do_download(self, url: str, download_type: str, quality: str, fmt: str):
        try:
            if download_type == TYPE_VIDEO:
                container = fmt.lower()
                fmt_str = VIDEO_FORMATS[quality]
                outtmpl = os.path.join(DOWNLOAD_DIR, f'%(title)s_{quality}.%(ext)s')
                ydl_opts = {
                    'format': fmt_str,
                    'outtmpl': outtmpl,
                    'ffmpeg_location': BASE_DIR,
                    'merge_output_format': container,
                    'progress_hooks': [self._progress_hook],
                    'quiet': True,
                    'no_warnings': True,
                }
            else:
                codec = AUDIO_CODEC_MAP[fmt]
                bitrate = quality.replace('k', '')
                outtmpl = os.path.join(DOWNLOAD_DIR, f'%(title)s_{quality}.%(ext)s')
                postprocessor = {
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': codec,
                }
                # WAV 為無損格式，不設定 preferredquality
                if codec != 'wav':
                    postprocessor['preferredquality'] = bitrate

                ydl_opts = {
                    'format': 'bestaudio/best',
                    'outtmpl': outtmpl,
                    'ffmpeg_location': BASE_DIR,
                    'postprocessors': [postprocessor],
                    'progress_hooks': [self._progress_hook],
                    'quiet': True,
                    'no_warnings': True,
                }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            self._set_status('✅ 擷取完成！', color='#2ECC71')
        except Exception as e:
            logging.error('下載失敗 url=%s quality=%s fmt=%s\n%s', url, quality, fmt, str(e), exc_info=True)
            self._set_status(f'❌ 擷取失敗：{e}', color='#E74C3C')
        finally:
            self._set_btn_state(True)

    # ------------------------------------------------------------------
    # 點擊「開始擷取」
    # ------------------------------------------------------------------
    def _start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            self._set_status('⚠️ 請輸入 YouTube 網址', color='#E74C3C')
            return

        download_type = self.type_var.get()
        quality = self.quality_var.get()
        fmt = self.fmt_var.get()

        self._set_btn_state(False)
        self._set_progress(0)
        self._set_status('正在解析影片資訊...', color='#1E90FF')

        thread = threading.Thread(
            target=self._do_download,
            args=(url, download_type, quality, fmt),
            daemon=True,
        )
        thread.start()


# ---------------------------------------------------------------------------
# 程式進入點
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    app = App()
    app.mainloop()
