"""Verwaltet kurze Benachrichtigungen, die nach einem Streamlit-Neulauf angezeigt werden.

Autor: Udo Schmidt
"""

from __future__ import annotations

import streamlit as st


_QUEUE_KEY = "_toast_notifications"


def queue_toast(message: str, *, icon: str = "✅") -> None:
    """Merkt eine kurze Benachrichtigung für den nächsten Streamlit-Run vor."""
    queue = list(st.session_state.get(_QUEUE_KEY, []))
    queue.append(
        {
            "message": str(message),
            "icon": str(icon),
        }
    )
    st.session_state[_QUEUE_KEY] = queue


def render_toasts() -> None:
    """Zeigt vorgemerkte Benachrichtigungen als Streamlit-Toasts an."""
    queue = list(st.session_state.pop(_QUEUE_KEY, []))

    for item in queue:
        st.toast(
            item.get("message", ""),
            icon=item.get("icon") or None,
        )
