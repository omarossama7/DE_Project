import pandas as pd
import numpy as np
from dash import Dash, html, dcc, Input, Output, State
import plotly.express as px

# ---------- Load integrated dataset ----------
# Make sure this CSV is in the same folder as app.py on Render & GitHub
df = pd.read_csv("merged_crashes_persons_clean.csv")

# Basic cleaning for the app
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
    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

if "num_killed" not in df.columns:
    df["num_killed"] = 0
df["num_killed"] = pd.to_numeric(df["num_killed"], errors="coerce").fillna(0)

ROLE_MAP = {
    "PEDESTRIAN": "NUMBER_OF_PEDESTRIANS_INJURED",
    "CYCLIST": "NUMBER_OF_CYCLIST_INJURED",
    "MOTORIST": "NUMBER_OF_MOTORIST_INJURED",
    "ALL": "NUMBER_OF_PERSONS_INJURED",
}

BOROUGHS = sorted([b for b in df.get("BOROUGH", pd.Series()).dropna().unique() if b != "nan"])
YEARS = sorted(df["YEAR"].dropna().unique().astype(int))

def apply_search(text, current_boroughs, current_years, current_role):
    """Very simple search parser: detect borough names, years, and role keywords."""
    if not text:
        return current_boroughs, current_years, current_role

    t = text.upper()

    # Boroughs
    detected_boros = [b for b in BOROUGHS if b in t]
    if detected_boros:
        current_boroughs = detected_boros

    # Years
    tokens = t.split()
    detected_years = []
    for tok in tokens:
        if tok.isdigit() and len(tok) == 4:
            y = int(tok)
            if y in YEARS:
                detected_years.append(y)
    if detected_years:
        current_years = detected_years

    # Roles
    if "PEDESTRIAN" in t:
        current_role = "PEDESTRIAN"
    elif "CYCLIST" in t or "BICYCLIST" in t:
        current_role = "CYCLIST"
    elif "MOTORIST" in t or "DRIVER" in t:
        current_role = "MOTORIST"

    return current_boroughs, current_years, current_role

def filter_data(boroughs, years, role):
    dff = df.copy()
    if boroughs:
        dff = dff[dff["BOROUGH"].isin(boroughs)]
    if years:
        dff = dff[dff["YEAR"].isin(years)]
    injury_col = ROLE_MAP.get(role, "NUMBER_OF_PERSONS_INJURED")
    return dff, injury_col

# ---------- Dash app ----------
app = Dash(__name__)
server = app.server  # for gunicorn: app:server

app.layout = html.Div(
    style={"fontFamily": "Arial, sans-serif", "padding": "20px"},
    children=[
        html.H1("NYC Motor Vehicle Collisions – Interactive Report"),
        html.P(
            "Use the filters or type a natural query like "
            "'Brooklyn 2020 pedestrian crashes' and click Generate Report."
        ),

        # Filters row
        html.Div(
            style={"display": "flex", "gap": "20px", "flexWrap": "wrap"},
            children=[
                html.Div(
                    style={"minWidth": "200px"},
                    children=[
                        html.Label("Borough"),
                        dcc.Dropdown(
                            options=[{"label": b.title(), "value": b} for b in BOROUGHS],
                            value=[],
                            multi=True,
                            id="borough-dropdown",
                            placeholder="Select borough(s)",
                        ),
                    ],
                ),
                html.Div(
                    style={"minWidth": "200px"},
                    children=[
                        html.Label("Year"),
                        dcc.Dropdown(
                            options=[{"label": int(y), "value": int(y)} for y in YEARS],
                            value=[],
                            multi=True,
                            id="year-dropdown",
                            placeholder="Select year(s)",
                        ),
                    ],
                ),
                html.Div(
                    style={"minWidth": "200px"},
                    children=[
                        html.Label("Role"),
                        dcc.Dropdown(
                            options=[
                                {"label": "All persons", "value": "ALL"},
                                {"label": "Pedestrians", "value": "PEDESTRIAN"},
                                {"label": "Cyclists", "value": "CYCLIST"},
                                {"label": "Motorists", "value": "MOTORIST"},
                            ],
                            value="ALL",
                            clearable=False,
                            id="role-dropdown",
                        ),
                    ],
                ),
            ],
        ),

        html.Br(),

        # Search + button
        html.Div(
            style={"display": "flex", "gap": "10px", "flexWrap": "wrap", "alignItems": "center"},
            children=[
                html.Div(
                    style={"flex": "1 1 300px"},
                    children=[
                        html.Label("Search query"),
                        dcc.Input(
                            id="search-input",
                            type="text",
                            placeholder="e.g. Brooklyn 2020 pedestrian crashes",
                            style={"width": "100%", "padding": "8px"},
                        ),
                    ],
                ),
                html.Button(
                    "Generate Report",
                    id="generate-button",
                    n_clicks=0,
                    style={
                        "padding": "10px 20px",
                        "backgroundColor": "#007bff",
                        "color": "white",
                        "border": "none",
                        "borderRadius": "5px",
                        "cursor": "pointer",
                        "fontWeight": "bold",
                    },
                ),
            ],
        ),

        html.Hr(),

        # Summary cards
        html.Div(
            id="summary-cards",
            style={"display": "flex", "gap": "20px", "flexWrap": "wrap"},
        ),

        html.Br(),

        # Charts grid
        html.Div(
            style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "20px"},
            children=[
                dcc.Graph(id="time-series-chart"),
                dcc.Graph(id="borough-bar-chart"),
                dcc.Graph(id="hourly-line-chart"),
                dcc.Graph(id="factor-bar-chart"),
            ],
        ),
    ],
)

# ---------- Callbacks ----------

@app.callback(
    [
        Output("summary-cards", "children"),
        Output("time-series-chart", "figure"),
        Output("borough-bar-chart", "figure"),
        Output("hourly-line-chart", "figure"),
        Output("factor-bar-chart", "figure"),
    ],
    Input("generate-button", "n_clicks"),
    [
        State("borough-dropdown", "value"),
        State("year-dropdown", "value"),
        State("role-dropdown", "value"),
        State("search-input", "value"),
    ],
)
def update_report(n_clicks, boroughs, years, role, search_text):
    boroughs, years, role = apply_search(search_text, boroughs, years, role)
    dff, injury_col = filter_data(boroughs, years, role)

    if dff.empty:
        empty_fig = px.scatter(title="No data for the selected filters/search.")
        cards = [
            html.Div("No data for the selected filters/search.", style={"color": "red"})
        ]
        return cards, empty_fig, empty_fig, empty_fig, empty_fig

    # Summary metrics
    total_crashes = dff["COLLISION_ID"].nunique()
    total_injured = dff[injury_col].sum()
    total_killed = dff["num_killed"].sum()

    cards = [
        html.Div(
            style={
                "padding": "10px 15px",
                "borderRadius": "8px",
                "backgroundColor": "#f5f5f5",
                "minWidth": "160px",
            },
            children=[
                html.Div("Total Crashes", style={"fontSize": "12px", "color": "#555"}),
                html.Div(f"{total_crashes:,}", style={"fontSize": "20px", "fontWeight": "bold"}),
            ],
        ),
        html.Div(
            style={
                "padding": "10px 15px",
                "borderRadius": "8px",
                "backgroundColor": "#f5f5f5",
                "minWidth": "160px",
            },
            children=[
                html.Div("Total Injured", style={"fontSize": "12px", "color": "#555"}),
                html.Div(f"{int(total_injured):,}", style={"fontSize": "20px", "fontWeight": "bold"}),
            ],
        ),
        html.Div(
            style={
                "padding": "10px 15px",
                "borderRadius": "8px",
                "backgroundColor": "#f5f5f5",
                "minWidth": "160px",
            },
            children=[
                html.Div("Total Killed", style={"fontSize": "12px", "color": "#555"}),
                html.Div(f"{int(total_killed):,}", style={"fontSize": "20px", "fontWeight": "bold", "color": "red"}),
            ],
        ),
    ]

    # Time-series (year)
    ts = (
        dff.groupby("YEAR")[injury_col]
        .sum()
        .reset_index()
        .sort_values("YEAR")
    )
    fig_ts = px.line(
        ts, x="YEAR", y=injury_col,
        markers=True,
        title="Injuries over Time (by Year)",
    )

    # Injuries by borough
    if "BOROUGH" in dff.columns:
        bb = (
            dff.groupby("BOROUGH")[injury_col]
            .sum()
            .reset_index()
            .sort_values(injury_col, ascending=False)
        )
        fig_boro = px.bar(
            bb, x="BOROUGH", y=injury_col,
            title="Injuries by Borough",
        )
    else:
        fig_boro = px.bar(title="Borough information not available.")

    # Hour-of-day injuries
    if "CRASH_HOUR" in dff.columns:
        hh = (
            dff.groupby("CRASH_HOUR")[injury_col]
            .sum()
            .reset_index()
            .sort_values("CRASH_HOUR")
        )
        fig_hour = px.line(
            hh, x="CRASH_HOUR", y=injury_col,
            markers=True,
            title="Injuries by Hour of Day",
        )
    else:
        fig_hour = px.line(title="Crash hour not available.")

    # Contributing factors
    if "CONTRIBUTING_FACTOR_VEHICLE_1" in dff.columns:
        cf = (
            dff.groupby("CONTRIBUTING_FACTOR_VEHICLE_1")[injury_col]
            .sum()
            .reset_index()
        )
        cf = cf.sort_values(injury_col, ascending=False).head(10)
        fig_factor = px.bar(
            cf,
            x="CONTRIBUTING_FACTOR_VEHICLE_1",
            y=injury_col,
            title="Top 10 Contributing Factors by Injuries",
        )
        fig_factor.update_layout(xaxis_tickangle=45)
    else:
        fig_factor = px.bar(title="Contributing factors not available.")

    return cards, fig_ts, fig_boro, fig_hour, fig_factor

if __name__ == "__main__":
    app.run_server(debug=True)
