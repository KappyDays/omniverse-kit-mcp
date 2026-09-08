"""Workspace may return a WindowHandle, not the owning ui.Window."""


def close_window(window):
    if window is None:
        return
    window.visible = False
    destroy = getattr(window, "destroy", None)
    if callable(destroy):
        destroy()
