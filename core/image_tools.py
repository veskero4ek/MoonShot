from PIL import Image, ImageEnhance, ImageOps

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QImage, QImageReader, QPainter, QColor
)


MAX_PIXELS = 24_000_000


def validate_size(width, height):

    if (
        width < 1
        or height < 1
        or width > 12000
        or height > 12000
        or width * height > MAX_PIXELS
    ):

        raise ValueError(
            "Image exceeds the supported size "
            "(24 megapixels)."
        )


def normalize_image(image):

    if image.isNull():
        raise ValueError("Invalid image.")

    validate_size(
        image.width(), image.height()
    )

    result = image.convertToFormat(
        QImage.Format.Format_RGBA8888
    )

    result.setDevicePixelRatio(1)

    return result


def load_image(path):

    reader = QImageReader(str(path))

    reader.setAutoTransform(True)

    size = reader.size()

    if size.isValid():

        validate_size(
            size.width(), size.height()
        )

    image = reader.read()

    if image.isNull():
        raise ValueError(reader.errorString())

    return normalize_image(image)


def to_pillow(image):

    image = image.convertToFormat(
        QImage.Format.Format_RGBA8888
    )

    return Image.frombytes(
        "RGBA",
        (image.width(), image.height()),
        bytes(image.constBits()),
        "raw",
        "RGBA",
        image.bytesPerLine(),
        1
    )


def to_qimage(image):

    image = image.convert("RGBA")

    data = image.tobytes()

    return QImage(
        data,
        image.width,
        image.height,
        image.width * 4,
        QImage.Format.Format_RGBA8888
    ).copy()


def process_image(
    source,
    brightness=0,
    contrast=0,
    saturation=0,
    sharpness=0,
    preset="Original"
):

    image = to_pillow(source)

    alpha = image.getchannel("A")

    rgb = image.convert("RGB")

    # Фильтры

    if preset == "Mono":

        rgb = ImageOps.grayscale(
            rgb
        ).convert("RGB")

    elif preset == "Warm":

        overlay = Image.new(
            "RGB", rgb.size, "#E8A15B"
        )

        rgb = Image.blend(
            rgb, overlay, 0.13
        )

    elif preset == "Cold":

        overlay = Image.new(
            "RGB", rgb.size, "#6099E8"
        )

        rgb = Image.blend(
            rgb, overlay, 0.13
        )

    elif preset == "Vintage":

        gray = ImageOps.grayscale(rgb)

        sepia = ImageOps.colorize(
            gray,
            "#292017",
            "#F4D6A3"
        )

        rgb = Image.blend(
            rgb, sepia, 0.55
        )

    elif preset == "Vivid":

        rgb = ImageEnhance.Color(
            rgb
        ).enhance(1.45)

        rgb = ImageEnhance.Contrast(
            rgb
        ).enhance(1.15)

    # Ручные настройки

    if brightness:

        rgb = ImageEnhance.Brightness(
            rgb
        ).enhance(
            max(0, 1 + brightness / 100)
        )

    if contrast:

        rgb = ImageEnhance.Contrast(
            rgb
        ).enhance(
            max(0, 1 + contrast / 100)
        )

    if saturation:

        rgb = ImageEnhance.Color(
            rgb
        ).enhance(
            max(0, 1 + saturation / 100)
        )

    if sharpness:

        rgb = ImageEnhance.Sharpness(
            rgb
        ).enhance(
            max(0, 1 + sharpness / 50)
        )

    rgb.putalpha(alpha)

    return to_qimage(rgb)


def flatten_image(image):

    # Белый фон для форматов без прозрачности.

    result = QImage(
        image.size(),
        QImage.Format.Format_RGB32
    )

    result.fill(QColor("#FFFFFF"))

    painter = QPainter(result)

    painter.drawImage(0, 0, image)

    painter.end()

    return result
