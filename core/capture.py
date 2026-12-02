from PySide6.QtWidgets import QApplication


class ScreenCapture:

    @staticmethod
    def capture_fullscreen():

        screen = QApplication.primaryScreen()

        if screen is None:
            raise RuntimeError(
                "No display detected."
            )

        screenshot = screen.grabWindow(0)

        if screenshot.isNull():
            raise RuntimeError(
                "Unable to capture the screen."
            )

        screenshot.setDevicePixelRatio(1)
        return screenshot

    @staticmethod
    def copy_to_clipboard(screenshot):

        QApplication.clipboard().setPixmap(
            screenshot
        )

    @staticmethod
    def save_image(screenshot, path):

        if not path.lower().endswith(".png"):
            path += ".png"

        if not screenshot.save(path, "PNG"):
            raise RuntimeError(
                "Unable to save the image."
            )

        return path
