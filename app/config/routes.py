"""Page file paths, in ONE place.

Paths are relative to app/streamlit_app.py (that is how Streamlit resolves them).
Use these constants with st.page_link / st.switch_page instead of typing paths.

Why the folder is called "views" and not "pages": if a folder named "pages" sits next
to the entry script, Streamlit starts in its OLD multipage mode and can run a page
without app/streamlit_app.py. Then "from app..." imports fail. Keep the name "views".
"""

HOME = "views/home.py"
