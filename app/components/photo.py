"""Photo input for City pages (CITY-003, doc 02 section 5 "Photo input").

    photo = photo_input("city_fix")      # bytes, or None when there is no photo
    if photo:
        jpeg = images.prepare(photo)    # always prepare before anything else

Sits ABOVE the chat. The photo stays in memory only; it is never saved (NFR-IMG-02).
"""

import streamlit as st

PHOTO_TYPES = ["jpg", "jpeg", "png", "webp"]
REMINDER = "Please don't include faces or license plates."
PREVIEW_WIDTH = 200


def _widget_keys(key: str) -> tuple[str, str]:
    return f"{key}_camera", f"{key}_upload"


def clear_photo(key: str) -> None:
    """Forget the photo (for Start over). Removing a widget's key resets that widget."""
    for widget_key in _widget_keys(key):
        st.session_state.pop(widget_key, None)


def photo_input(key: str) -> bytes | None:
    """Expander with Take photo / Upload photo tabs. Returns the image bytes or None."""
    camera_key, upload_key = _widget_keys(key)
    with st.expander("Add a photo", icon=":material/photo_camera:"):
        st.caption(REMINDER)
        take_tab, upload_tab = st.tabs(["Take photo", "Upload photo"])
        with take_tab:
            taken = st.camera_input("Take a photo", key=camera_key)
        with upload_tab:
            uploaded = st.file_uploader("Upload a photo", type=PHOTO_TYPES, key=upload_key)
        photo = taken or uploaded
        if photo is None:
            return None
        data = photo.getvalue()
        try:
            st.image(data, width=PREVIEW_WIDTH, caption="Your photo")
        except Exception:  # a file the browser can't show (e.g. HEIC); prepare() explains it
            st.caption("Preview not available for this file.")
        return data
