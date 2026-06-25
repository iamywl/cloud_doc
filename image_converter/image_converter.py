#!/usr/bin/env python3
"""
이미지 변환기 (GUI)
- 사진을 300px x 400px, 100KB 이내의 JPG 파일로 변환합니다.
- 파일 선택 버튼으로 이미지를 등록합니다.

필요 패키지:
    pip install pillow   (또는 conda install pillow)
"""

import os
import io
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import Image, ImageTk

# 변환 목표 설정
TARGET_WIDTH = 300
TARGET_HEIGHT = 400
MAX_SIZE_BYTES = 100 * 1024  # 100KB


def convert_image(src_path, dst_path,
                  width=TARGET_WIDTH, height=TARGET_HEIGHT,
                  max_bytes=MAX_SIZE_BYTES):
    """이미지를 지정 크기로 리사이즈하고 100KB 이내의 JPG로 저장한다.

    반환값: 최종 파일 크기(bytes)
    """
    img = Image.open(src_path)

    # 투명도(RGBA, P 등)가 있는 경우 흰 배경 위에 합성하여 RGB로 변환
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        img = background
    else:
        img = img.convert("RGB")

    # 정확히 300x400으로 리사이즈 (LANCZOS: 고품질 축소)
    img = img.resize((width, height), Image.LANCZOS)

    # 품질을 낮춰가며 100KB 이내가 되도록 반복 저장
    quality = 95
    data = None
    while quality >= 10:
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=quality, optimize=True)
        size = buffer.tell()
        if size <= max_bytes:
            data = buffer.getvalue()
            break
        quality -= 5

    # 품질을 최저로 낮춰도 안 되면 마지막 결과라도 사용
    if data is None:
        data = buffer.getvalue()

    with open(dst_path, "wb") as f:
        f.write(data)

    return len(data)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("이미지 변환기 (300x400, 100KB 이내 JPG)")
        self.geometry("420x540")
        self.resizable(False, False)

        self.src_path = None
        self.preview_image = None  # GC 방지용 참조 보관

        self._build_ui()

    def _build_ui(self):
        # 안내 문구
        info = tk.Label(
            self,
            text="사진은 300px × 400px, 100KB 이내의 jpg 파일로 변환됩니다.",
            wraplength=380,
            justify="center",
            fg="#444",
        )
        info.pack(pady=(15, 10))

        # 파일 선택 버튼
        select_btn = tk.Button(self, text="이미지 선택", command=self.select_file,
                               width=20, height=2)
        select_btn.pack(pady=5)

        # 선택한 파일 경로 표시
        self.path_label = tk.Label(self, text="선택된 파일 없음", fg="#888",
                                   wraplength=380)
        self.path_label.pack(pady=5)

        # 미리보기 영역
        self.preview_label = tk.Label(self, text="(미리보기)", width=40, height=15,
                                      relief="groove", bg="#f5f5f5", fg="#999")
        self.preview_label.pack(pady=10)

        # 변환 버튼
        self.convert_btn = tk.Button(self, text="변환하여 저장", command=self.convert,
                                     width=20, height=2, state="disabled")
        self.convert_btn.pack(pady=5)

        # 상태 표시
        self.status_label = tk.Label(self, text="", fg="#0a0")
        self.status_label.pack(pady=10)

    def select_file(self):
        path = filedialog.askopenfilename(
            title="이미지 선택",
            filetypes=[
                ("이미지 파일", "*.jpg *.jpeg *.png *.bmp *.gif *.webp"),
                ("모든 파일", "*.*"),
            ],
        )
        if not path:
            return
        self._load_file(path)

    def _load_file(self, path):
        if not os.path.isfile(path):
            messagebox.showwarning("경고", f"파일을 찾을 수 없습니다.\n{path}")
            return
        self.src_path = path
        self.path_label.config(text=os.path.basename(path), fg="#333")
        self.convert_btn.config(state="normal")
        self.status_label.config(text="")
        self._show_preview(path)

    def _show_preview(self, path):
        try:
            img = Image.open(path)
            img.thumbnail((300, 300))
            self.preview_image = ImageTk.PhotoImage(img)
            self.preview_label.config(image=self.preview_image, text="")
        except Exception as e:
            self.preview_label.config(image="", text="미리보기 불가")
            messagebox.showwarning("경고", f"미리보기를 불러올 수 없습니다.\n{e}")

    def convert(self):
        if not self.src_path:
            return

        base = os.path.splitext(os.path.basename(self.src_path))[0]
        dst_path = filedialog.asksaveasfilename(
            title="저장 위치 선택",
            defaultextension=".jpg",
            initialfile=f"{base}_converted.jpg",
            filetypes=[("JPEG 파일", "*.jpg")],
        )
        if not dst_path:
            return

        try:
            size = convert_image(self.src_path, dst_path)
            kb = size / 1024
            self.status_label.config(
                text=f"변환 완료! ({kb:.1f}KB)\n{dst_path}", fg="#0a0"
            )
            messagebox.showinfo(
                "완료",
                f"변환이 완료되었습니다.\n\n"
                f"크기: 300 × 400 px\n"
                f"용량: {kb:.1f}KB\n"
                f"저장 위치: {dst_path}",
            )
        except Exception as e:
            self.status_label.config(text="변환 실패", fg="#c00")
            messagebox.showerror("오류", f"변환 중 오류가 발생했습니다.\n{e}")


if __name__ == "__main__":
    App().mainloop()
