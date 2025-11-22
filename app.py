# This will create app.py in /content

import pandas as pd
import numpy as np
from dash import Dash, html, dcc, Input, Output, State
import plotly.express as px

df = pd.read_csv("merged_crashes_persons_clean.csv")

df["YEAR"] = pd.to_numeric(df["YEAR"], errors="coerce")
if "BOROUGH" in df.columns:
    df["BOROUGH"] = df["BOROUGH"].astype(str).str.upper()

for col in [
    "NUMBER_OF_PERSONS_INJURED",
    "NUMBER_OF_PEDESTRIANS_INJURED",
    "NUMBER_OF_CYCLIST_INJURED",
    "NUMBER_OF_MOTORIST_INJURED",
]:
    if col not in df.columns:
        df[col] = 0

ROLE_MAP = {
    "PEDESTRIAN": "NUMBER_OF_PEDESTRIANS_INJURED",
    "CYCLIST": "NUMBER_OF_CYCLIST_INJURED",
    "MOTORIST": "NUMBER_OF_MOTORIST_INJURED",
    "ALL": "NUMBER_OF_PERSONS_INJURED",
}

BOROUGHS = sorted([b for b in df["BOROUGH"].dropna().unique() if b != "nan"])
YEARS = sorted(df["YEAR"].dropna().unique().astype(int))

def apply_search(text, current_boroughs, current_years, current_role):
    if not text:
        return current_boroughs, current_years, current_role

    t = text.upper()

    detected_boros = [b for b in BOROUGHS if b in t]
    if detected_boros:
        current_boroughs = detected_boros

    tokens = t.split()
    detected_years = []
    for tok in tokens:
        if tok.isdigit() and len(tok) == 4:
            y = int(tok)
            if y in YEARS:
                detected_years.append(y)
    if detected_years:
        current_years = detected_years

    if "PEDESTRIAN" in t:
        current_role = "PEDESTRIAN"
    elif "CYCLIST" in t:
        current_role = "CYCLIST"
    elif "MOTORIST" in t:
        current_role = "MOTORIST"

    return current_boroughs, current_years, current_role

def filter_data(boroughs, years, role):
    dff = df.copy()
    if boroughs:
        dff = dff[dff["BOROUGH"].isin(boroughs)]
    if years:
        dff = dff[dff["YEAR"].isin(years)]
    return dff, ROLE_MAP.get(role, "NUMBER_OF_PERSONS_INJURED")

app = Dash(__name__)
app.title = "NYC Collisions – Interactive Report"

app.layout = html.Div(
    style={"fontFamily": "Arial", "padding": "20px"},
    children=[
        html.H1("NYC Motor Vehicle Collisions – Interactive Report"),

        html.Div(
            children=[
                html.Label("Borough"),
                dcc.Dropdown(
                    options=[{"label": b.title(), "value": b} for b in BOROUGHS],
                    id="borough-dropdown",
                    value=[],
                    multi=True
                ),
                html.Br(),

                html.Label("Year"),
                dcc.Dropdown(
                    options=[{"label": y, "value": y} for y in YEARS],
                    id="year-dropdown",
                    value=[],
                    multi=True
                ),
                html.Br(),

                html.Label("Role"),
                dcc.Dropdown(
                    options=[
                        {"label": "All", "value": "ALL"},
                        {"label": "Pedestrian", "value": "PEDESTRIAN"},
                        {"label": "Cyclist", "value": "CYCLIST"},
                        {"label": "Motorist", "value": "MOTORIST"},
                    ],
                    id="role-dropdown",
                    value="ALL"
                ),
                html.Br(),

                html.Label("Search Query"),
                dcc.Input(
                    id="search-input",
