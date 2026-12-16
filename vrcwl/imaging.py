"""Pillow（画像処理）の読み込み。入っていなければ各名前は None になり、画像なしで動く。"""

try:
    from PIL import Image, ImageDraw, ImageFont, ImageTk
except ImportError:
    Image = ImageDraw = ImageFont = ImageTk = None

HAS_PIL = Image is not None
