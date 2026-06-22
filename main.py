import io
import os
import sys
import logging
import threading

import requests
import customtkinter as ctk
from customtkinter import CTkImage
from PIL import Image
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
# 常數定義
# ---------------------------------------------------------------------------
TYPE_VIDEO = '下載影片'
TYPE_AUDIO = '僅下載音訊'

VIDEO_QUALITY_OPTIONS = ['2160p', '1440p', '1080p', '720p', '480p', '240p']
AUDIO_QUALITY_OPTIONS = ['320k', '192k', '128k']

VIDEO_FORMAT_OPTIONS = ['MP4', 'MKV', 'WebM']
AUDIO_FORMAT_OPTIONS = ['MP3', 'M4A', 'WAV']

VIDEO_FORMATS = {
    '2160p': 'bestvideo[height<=2160]+bestaudio/best[height<=2160]/best',
    '1440p': 'bestvideo[height<=1440]+bestaudio/best[height<=1440]/best',
    '1080p': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best',
    '720p':  'bestvideo[height<=720]+bestaudio/best[height<=720]/best',
    '480p':  'bestvideo[height<=480]+bestaudio/best[height<=480]/best',
    '240p':  'bestvideo[height<=240]+bestaudio/best[height<=240]/best',
}

AUDIO_CODEC_MAP = {
    'MP3': 'mp3',
    'M4A': 'm4a',
    'WAV': 'wav',
}

THUMB_W, THUMB_H = 192, 108  # 16:9 縮圖尺寸


# ---------------------------------------------------------------------------
# 主應用程式類別
# ---------------------------------------------------------------------------
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title('YouTube 影音擷取研究工具')
        self.geometry('720x740')
        self.resizable(False, False)

        ctk.set_appearance_mode('System')
        ctk.set_default_color_theme('blue')

        self._cancel_event = threading.Event()
        self._ctk_thumb = None    # 防止 CTkImage 被 GC 回收
        self._batch_index = 0     # 目前下載的第幾個（供 progress_hook 顯示用）
        self._batch_total = 0     # 本次批量總數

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

        # ── 標題 ──────────────────────────────────────────────────────
        ctk.CTkLabel(
            frame,
            text='🎥 影音擷取研究工具',
            font=ctk.CTkFont(size=22, weight='bold'),
        ).grid(row=0, column=0, columnspan=2, pady=(24, 14))

        # ── 網址輸入區標題列（提示標籤 + 載入預覽按鈕並排）────────────
        ctk.CTkLabel(
            frame,
            text='請貼上網址（支援批量下載，一行一個網址）',
            font=ctk.CTkFont(size=12),
            text_color='gray',
            anchor='w',
        ).grid(row=1, column=0, padx=(20, 6), pady=(0, 4), sticky='w')

        self.preview_btn = ctk.CTkButton(
            frame,
            text='載入預覽',
            height=30,
            font=ctk.CTkFont(size=12),
            command=self._load_preview,
        )
        self.preview_btn.grid(row=1, column=1, padx=(6, 20), pady=(0, 4), sticky='e')

        # ── 多行網址輸入框 ────────────────────────────────────────────
        self.url_textbox = ctk.CTkTextbox(
            frame,
            height=90,
            font=ctk.CTkFont(size=13),
            corner_radius=8,
        )
        self.url_textbox.grid(row=2, column=0, columnspan=2, padx=20, pady=(0, 10), sticky='ew')

        # ── 預覽區塊 ──────────────────────────────────────────────────
        preview_frame = ctk.CTkFrame(
            frame, corner_radius=10,
            fg_color=('gray88', 'gray22'),
        )
        preview_frame.grid(row=3, column=0, columnspan=2, padx=20, pady=(0, 12), sticky='ew')
        preview_frame.grid_columnconfigure(1, weight=1)

        self.thumb_label = ctk.CTkLabel(
            preview_frame,
            text='🎬',
            font=ctk.CTkFont(size=40),
            width=THUMB_W,
            height=THUMB_H,
        )
        self.thumb_label.grid(row=0, column=0, rowspan=2, padx=12, pady=12)

        self.info_title = ctk.CTkLabel(
            preview_frame,
            text='尚未載入，請輸入網址後點擊「載入預覽」',
            font=ctk.CTkFont(size=13, weight='bold'),
            wraplength=360,
            anchor='w',
            justify='left',
        )
        self.info_title.grid(row=0, column=1, padx=(4, 14), pady=(14, 2), sticky='sw')

        self.info_duration = ctk.CTkLabel(
            preview_frame,
            text='',
            font=ctk.CTkFont(size=12),
            text_color='gray',
            anchor='w',
        )
        self.info_duration.grid(row=1, column=1, padx=(4, 14), pady=(2, 14), sticky='nw')

        # ── 選項區（3 欄子框架：下載類型 / 畫質 / 輸出格式）──────────
        opts_frame = ctk.CTkFrame(frame, fg_color='transparent')
        opts_frame.grid(row=4, column=0, columnspan=2, padx=20, pady=(0, 10), sticky='ew')
        opts_frame.grid_columnconfigure(0, weight=1)
        opts_frame.grid_columnconfigure(1, weight=1)
        opts_frame.grid_columnconfigure(2, weight=1)

        ctk.CTkLabel(opts_frame, text='下載類型', font=ctk.CTkFont(size=13)).grid(
            row=0, column=0, padx=(0, 4), pady=(0, 4), sticky='w')
        ctk.CTkLabel(opts_frame, text='畫質 / 音質', font=ctk.CTkFont(size=13)).grid(
            row=0, column=1, padx=4, pady=(0, 4), sticky='w')
        ctk.CTkLabel(opts_frame, text='輸出格式', font=ctk.CTkFont(size=13)).grid(
            row=0, column=2, padx=(4, 0), pady=(0, 4), sticky='w')

        self.type_var = ctk.StringVar(value=TYPE_VIDEO)
        self.type_menu = ctk.CTkOptionMenu(
            opts_frame,
            values=[TYPE_VIDEO, TYPE_AUDIO],
            variable=self.type_var,
            command=self._on_type_change,
            height=36,
            font=ctk.CTkFont(size=13),
        )
        self.type_menu.grid(row=1, column=0, padx=(0, 4), sticky='ew')

        self.quality_var = ctk.StringVar(value=VIDEO_QUALITY_OPTIONS[2])  # 預設 1080p
        self.quality_menu = ctk.CTkOptionMenu(
            opts_frame,
            values=VIDEO_QUALITY_OPTIONS,
            variable=self.quality_var,
            height=36,
            font=ctk.CTkFont(size=13),
        )
        self.quality_menu.grid(row=1, column=1, padx=4, sticky='ew')

        self.fmt_var = ctk.StringVar(value=VIDEO_FORMAT_OPTIONS[0])  # 預設 MP4
        self.fmt_menu = ctk.CTkOptionMenu(
            opts_frame,
            values=VIDEO_FORMAT_OPTIONS,
            variable=self.fmt_var,
            height=36,
            font=ctk.CTkFont(size=13),
        )
        self.fmt_menu.grid(row=1, column=2, padx=(4, 0), sticky='ew')

        # ── 警告標語 ──────────────────────────────────────────────────
        ctk.CTkLabel(
            frame,
            text='⚠️ 提示：為確保相容性，強制輸出 MP4 可能會觸發重新轉檔，這會耗費較長的時間，請耐心等候。',
            font=ctk.CTkFont(size=11),
            text_color=('#9A6700', '#FFA500'),
            wraplength=640,
            justify='left',
        ).grid(row=5, column=0, columnspan=2, padx=20, pady=(0, 10), sticky='w')

        # ── 狀態標籤 ──────────────────────────────────────────────────
        self.status_label = ctk.CTkLabel(
            frame,
            text='準備就緒',
            font=ctk.CTkFont(size=13),
            text_color='gray',
        )
        self.status_label.grid(row=6, column=0, columnspan=2, padx=20, pady=(0, 6))

        # ── 進度條 ────────────────────────────────────────────────────
        self.progress_bar = ctk.CTkProgressBar(frame, height=14)
        self.progress_bar.set(0)
        self.progress_bar.grid(row=7, column=0, columnspan=2, padx=20, pady=(0, 14), sticky='ew')

        # ── 操作按鈕（並排） ──────────────────────────────────────────
        self.download_btn = ctk.CTkButton(
            frame,
            text='▶  開始擷取',
            height=46,
            font=ctk.CTkFont(size=15, weight='bold'),
            fg_color=('#2ECC71', '#27AE60'),
            hover_color=('#27AE60', '#1E8449'),
            command=self._start_download,
        )
        self.download_btn.grid(row=8, column=0, padx=(20, 6), pady=(0, 24), sticky='ew')

        self.stop_btn = ctk.CTkButton(
            frame,
            text='⏹  停止擷取',
            height=46,
            font=ctk.CTkFont(size=15, weight='bold'),
            fg_color=('#E74C3C', '#C0392B'),
            hover_color=('#C0392B', '#A93226'),
            state='disabled',
            command=self._stop_download,
        )
        self.stop_btn.grid(row=8, column=1, padx=(6, 20), pady=(0, 24), sticky='ew')

    # ------------------------------------------------------------------
    # 工具：從多行輸入框取得非空網址清單
    # ------------------------------------------------------------------
    def _get_url_list(self) -> list[str]:
        content = self.url_textbox.get('1.0', 'end')
        return [u.strip() for u in content.splitlines() if u.strip()]

    # ------------------------------------------------------------------
    # 類型切換：同步更新畫質與格式選單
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
    # Thread-safe UI 更新工具
    # ------------------------------------------------------------------
    def _set_status(self, text: str, color: str = 'gray'):
        self.after(0, lambda: self.status_label.configure(text=text, text_color=color))

    def _set_progress(self, value: float):
        self.after(0, lambda: self.progress_bar.set(value))

    def _set_downloading(self, active: bool):
        def _update():
            if active:
                self.download_btn.configure(state='disabled')
                self.stop_btn.configure(state='normal')
                self.preview_btn.configure(state='disabled')
                self.type_menu.configure(state='disabled')
                self.quality_menu.configure(state='disabled')
                self.fmt_menu.configure(state='disabled')
            else:
                self.download_btn.configure(state='normal')
                self.stop_btn.configure(state='disabled')
                self.preview_btn.configure(state='normal')
                self.type_menu.configure(state='normal')
                self.quality_menu.configure(state='normal')
                self.fmt_menu.configure(state='normal')
        self.after(0, _update)

    # ------------------------------------------------------------------
    # 縮圖 / 影片資訊預覽（僅預覽第一行網址）
    # ------------------------------------------------------------------
    def _load_preview(self):
        urls = self._get_url_list()
        if not urls:
            self._set_status('⚠️ 請輸入 YouTube 網址', color='#E74C3C')
            return
        self.after(0, lambda: self.preview_btn.configure(state='disabled'))
        self._set_status('正在載入影片資訊...', color='#1E90FF')
        # 批量模式下僅預覽第一行
        threading.Thread(target=self._fetch_preview, args=(urls[0],), daemon=True).start()

    def _fetch_preview(self, url: str):
        try:
            ydl_opts = {'quiet': True, 'no_warnings': True, 'noplaylist': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            title = info.get('title', '未知標題')
            duration_secs = int(info.get('duration') or 0)
            thumbnail_url = info.get('thumbnail', '')

            mins, secs = divmod(duration_secs, 60)
            hours, mins = divmod(mins, 60)
            if hours > 0:
                duration_str = f'⏱  {hours:02d}:{mins:02d}:{secs:02d}'
            else:
                duration_str = f'⏱  {mins:02d}:{secs:02d}'

            if thumbnail_url:
                resp = requests.get(thumbnail_url, timeout=15)
                img = Image.open(io.BytesIO(resp.content)).convert('RGB')
                img = img.resize((THUMB_W, THUMB_H), Image.LANCZOS)
                ctk_img = CTkImage(light_image=img, dark_image=img, size=(THUMB_W, THUMB_H))
                self._ctk_thumb = ctk_img  # 保留參照，防止 GC
                self.after(0, lambda: self.thumb_label.configure(image=ctk_img, text=''))

            self.after(0, lambda: self.info_title.configure(text=title))
            self.after(0, lambda: self.info_duration.configure(text=duration_str))
            self._set_status('✅ 預覽載入完成', color='#2ECC71')
        except Exception as e:
            logging.error('預覽載入失敗 url=%s\n%s', url, str(e), exc_info=True)
            self._set_status(f'❌ 預覽失敗：{e}', color='#E74C3C')
        finally:
            self.after(0, lambda: self.preview_btn.configure(state='normal'))

    # ------------------------------------------------------------------
    # 進度回呼（yt-dlp 從下載執行緒呼叫）
    # 第一重停止防護：在此檢查 cancel_event，若觸發則拋出例外強制中斷
    # ------------------------------------------------------------------
    def _progress_hook(self, d: dict):
        if self._cancel_event.is_set():
            raise Exception('使用者強制停止下載')

        # 批量下載時在狀態中顯示 (x/n)
        batch_prefix = f'({self._batch_index}/{self._batch_total}) ' if self._batch_total > 1 else ''

        status = d.get('status')
        if status == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate')
            downloaded = d.get('downloaded_bytes', 0)
            if total and total > 0:
                pct = downloaded / total
                self._set_progress(pct)
                self._set_status(f'{batch_prefix}下載中... {pct * 100:.1f}%', color='#1E90FF')
        elif status == 'finished':
            self._set_progress(1.0)
            self._set_status(f'{batch_prefix}後置處理中（FFmpeg 合併/轉換）...', color='#FFA500')

    # ------------------------------------------------------------------
    # 下載邏輯（批量，背景執行緒）
    # ------------------------------------------------------------------
    def _do_download(self, url_list: list[str], download_type: str, quality: str, fmt: str):
        total = len(url_list)
        self._batch_total = total
        failed_count = 0

        for index, url in enumerate(url_list):
            # 第二重防護：進入每個新任務前先檢查 stop_event
            if self._cancel_event.is_set():
                break

            self._batch_index = index + 1
            batch_label = f'({index + 1}/{total}) ' if total > 1 else ''
            self._set_status(f'{batch_label}正在解析影片資訊...', color='#1E90FF')
            self._set_progress(0)

            try:
                if download_type == TYPE_VIDEO:
                    container = fmt.lower()
                    outtmpl = os.path.join(DOWNLOAD_DIR, f'%(title)s_{quality}.%(ext)s')
                    ydl_opts = {
                        'format': VIDEO_FORMATS[quality],
                        'outtmpl': outtmpl,
                        'ffmpeg_location': BASE_DIR,
                        'merge_output_format': container,
                        'noplaylist': True,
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
                    if codec != 'wav':
                        postprocessor['preferredquality'] = bitrate
                    ydl_opts = {
                        'format': 'bestaudio/best',
                        'outtmpl': outtmpl,
                        'ffmpeg_location': BASE_DIR,
                        'noplaylist': True,
                        'postprocessors': [postprocessor],
                        'progress_hooks': [self._progress_hook],
                        'quiet': True,
                        'no_warnings': True,
                    }

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])

                # 下載成功後如果取消信號已觸發（進度 hook 中拋出但被 yt-dlp 吞掉的情況）
                if self._cancel_event.is_set():
                    break

                if total > 1:
                    self._set_status(f'✅ ({index + 1}/{total}) 完成，繼續下一個...', color='#2ECC71')

            except Exception as e:
                # 若是使用者觸發停止，跳出批量迴圈
                if self._cancel_event.is_set():
                    break
                # 否則記錄錯誤並繼續下一個
                failed_count += 1
                logging.error(
                    '下載失敗 url=%s quality=%s fmt=%s\n%s',
                    url, quality, fmt, str(e), exc_info=True,
                )
                self._set_status(
                    f'⚠️ ({index + 1}/{total}) 失敗，跳過繼續...',
                    color='#E67E22',
                )

        # ── 批量結束後的總結狀態 ──
        if self._cancel_event.is_set():
            self._set_status('⏹ 下載已停止', color='#E74C3C')
            self._set_progress(0)
        elif failed_count == 0:
            msg = f'✅ 全部完成！共 {total} 個' if total > 1 else '✅ 擷取完成！'
            self._set_status(msg, color='#2ECC71')
        else:
            success = total - failed_count
            self._set_status(
                f'⚠️ 完成 {success}/{total} 個，{failed_count} 個失敗（詳見 error_log.txt）',
                color='#E67E22',
            )

        self._set_downloading(False)

    # ------------------------------------------------------------------
    # 點擊「開始擷取」
    # ------------------------------------------------------------------
    def _start_download(self):
        url_list = self._get_url_list()
        if not url_list:
            self._set_status('⚠️ 請輸入 YouTube 網址', color='#E74C3C')
            return

        self._cancel_event.clear()
        download_type = self.type_var.get()
        quality = self.quality_var.get()
        fmt = self.fmt_var.get()

        self._set_downloading(True)
        self._set_progress(0)

        threading.Thread(
            target=self._do_download,
            args=(url_list, download_type, quality, fmt),
            daemon=True,
        ).start()

    # ------------------------------------------------------------------
    # 點擊「停止擷取」
    # ------------------------------------------------------------------
    def _stop_download(self):
        self._cancel_event.set()
        self._set_status('正在停止下載...', color='#E74C3C')
        self.after(0, lambda: self.stop_btn.configure(state='disabled'))


# ---------------------------------------------------------------------------
# 程式進入點
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    app = App()
    app.mainloop()
