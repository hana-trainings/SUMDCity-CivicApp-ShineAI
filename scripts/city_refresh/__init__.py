"""City permit data refresh tool (doc 06, stories CITY-701 to CITY-704).

Run it with `python scripts/refresh_city_data.py`. Each module does one job:
fetch -> parse_permits / parse_contacts -> compare -> write, plus links for the link check.
"""
