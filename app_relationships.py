from pathlib import Path
import os

import pandas as pd
import plotly.express as px
from dash import Dash, Input, Output, State, ctx, dash_table, dcc, html


DATA_PATH = Path(__file__).with_name("Donor dataset.xlsx")
FREQUENCY_ORDER = ["Once", "Yearly", "Monthly", "Weekly"]
FREQUENCY_COLORS = {
    "Once": "#b84a4a",
    "Yearly": "#d89b24",
    "Monthly": "#2f6f9f",
    "Weekly": "#287d5a",
}
FREQUENCY_RANK = {"Weekly": 4, "Monthly": 3, "Yearly": 2, "Once": 1}


def load_data() -> pd.DataFrame:
    df = pd.read_excel(DATA_PATH)
    df.columns = [str(col).strip() for col in df.columns]

    for col in df.columns:
        if df[col].dtype == "object":
            df[col] = df[col].astype("string").str.strip()
            df[col] = df[col].replace({"null": pd.NA, "": pd.NA})

    df = df[df["donation_frequency"].isin(FREQUENCY_ORDER)].copy()
    df["donation_frequency"] = pd.Categorical(
        df["donation_frequency"],
        categories=FREQUENCY_ORDER,
        ordered=True,
    )
    return df


def genre_rows(df: pd.DataFrame) -> pd.DataFrame:
    out = df[["id", "donation_frequency", "movie_genre"]].copy()
    out["movie_genre"] = out["movie_genre"].fillna("Missing").str.split("|")
    out = out.explode("movie_genre")
    out["movie_genre"] = out["movie_genre"].astype("string").str.strip()
    out.loc[out["movie_genre"].eq(""), "movie_genre"] = "Missing"
    return out


def top_category_table(
    df: pd.DataFrame,
    category: str,
    top_n: int,
    include_missing: bool = False,
) -> pd.DataFrame:
    work = df.copy()
    work[category] = work[category].fillna("Missing")

    if not include_missing:
        work = work[work[category].ne("Missing")]

    top_values = work[category].value_counts().head(top_n).index
    work = work[work[category].isin(top_values)]

    counts = (
        work.groupby([category, "donation_frequency"], observed=False)
        .size()
        .reset_index(name="donors")
    )
    totals = counts.groupby(category)["donors"].transform("sum")
    counts["share"] = counts["donors"] / totals
    counts["total_donors"] = totals
    counts[category] = pd.Categorical(
        counts[category],
        categories=work[category].value_counts().loc[top_values].index[::-1],
        ordered=True,
    )
    return counts


def filtered_by_frequency(df: pd.DataFrame, selected_frequencies: list[str]) -> pd.DataFrame:
    if not selected_frequencies:
        return df.copy()
    return df[df["donation_frequency"].astype(str).isin(selected_frequencies)].copy()


def top_combinations(df: pd.DataFrame, top_n: int) -> pd.DataFrame:
    combo = df[
        ["id", "donation_frequency", "car", "university", "favourite_colour", "movie_genre"]
    ].copy()
    combo["movie_genre"] = combo["movie_genre"].fillna("Missing").str.split("|")
    combo = combo.explode("movie_genre")

    for col in ["car", "university", "favourite_colour", "movie_genre"]:
        combo[col] = combo[col].fillna("Missing").astype("string").str.strip()
        combo.loc[combo[col].eq(""), col] = "Missing"

    grouped = (
        combo.groupby(
            ["donation_frequency", "car", "university", "favourite_colour", "movie_genre"],
            observed=True,
        )
        .agg(donors=("id", "count"))
        .reset_index()
    )
    grouped["frequency_rank"] = grouped["donation_frequency"].astype(str).map(FREQUENCY_RANK)
    grouped = grouped.sort_values(
        ["frequency_rank", "donors", "car", "university", "favourite_colour", "movie_genre"],
        ascending=[False, False, True, True, True, True],
    )
    grouped = grouped.head(top_n).copy()
    grouped.insert(0, "rank", range(1, len(grouped) + 1))
    return grouped[
        [
            "rank",
            "donation_frequency",
            "donors",
            "car",
            "university",
            "favourite_colour",
            "movie_genre",
        ]
    ]


df = load_data()
genres = genre_rows(df)

app = Dash(__name__)
app.title = "Donor Relationship Analysis"
server = app.server


def frequency_filter(prefix: str):
    options = ["All"] + FREQUENCY_ORDER
    return html.Div(
        [
            dcc.Store(id=f"{prefix}-store", data=FREQUENCY_ORDER),
            html.Div(
                [
                    html.Button(
                        option,
                        id=f"{prefix}-{option}",
                        type="button",
                        className="frequency-toggle",
                    )
                    for option in options
                ],
                className="frequency-toggle-group",
            ),
        ]
    )


def chart_panel(title: str, filter_prefix: str, graph_id: str):
    return html.Div(
        [
            html.Div(
                [
                    html.H2(title),
                    html.Div(
                        [
                            html.Label("Frequency filter"),
                            frequency_filter(filter_prefix),
                        ],
                        className="inline-filter",
                    ),
                ],
                className="chart-heading",
            ),
            dcc.Graph(id=graph_id, config={"displayModeBar": False}),
        ],
        className="panel",
    )

app.layout = html.Div(
    [
        html.Div(
            [
                html.H1("Donor Relationship Analysis"),
                html.P(
                    "Donation frequency compared with car, university, favourite colour, and movie genre."
                ),
            ],
            className="header",
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.Label("Top categories shown"),
                        dcc.Slider(
                            id="top-n",
                            min=5,
                            max=25,
                            step=1,
                            value=12,
                            marks={5: "5", 10: "10", 15: "15", 20: "20", 25: "25"},
                        ),
                    ],
                    className="control",
                ),
                html.Div(
                    [
                        html.Label("Relationship chart mode"),
                        dcc.RadioItems(
                            id="chart-mode",
                            options=[
                                {"label": "Counts", "value": "count"},
                                {"label": "Percent within category", "value": "share"},
                            ],
                            value="count",
                            inline=True,
                        ),
                    ],
                    className="control",
                ),
            ],
            className="controls",
        ),
        chart_panel(
            "Overall Donor Situation",
            "donor-frequency-filter",
            "donor-bar",
        ),
        html.Div(
            [
                chart_panel("Donation Frequency by Car Brand", "car-frequency-filter", "car-chart"),
                chart_panel(
                    "Donation Frequency by Favourite Colour",
                    "colour-frequency-filter",
                    "colour-chart",
                ),
            ],
            className="two-col",
        ),
        html.Div(
            [
                chart_panel(
                    "Donation Frequency by University",
                    "university-frequency-filter",
                    "university-chart",
                ),
                chart_panel(
                    "Donation Frequency by Movie Genre",
                    "genre-frequency-filter",
                    "genre-chart",
                ),
            ],
            className="two-col",
        ),
        html.Div(
            [
                html.Div(
                    [
                        html.H2("Top Donor Combinations"),
                        html.Div(
                            [
                                html.Label("Frequency filter"),
                                frequency_filter("combo-frequency-filter"),
                            ],
                            className="inline-filter",
                        ),
                    ],
                    className="table-heading",
                ),
                dcc.Graph(id="combo-ranking", config={"displayModeBar": False}),
                dash_table.DataTable(
                    id="combo-table",
                    columns=[
                        {"name": "Rank", "id": "rank"},
                        {"name": "Donation Frequency", "id": "donation_frequency"},
                        {"name": "Donors", "id": "donors"},
                        {"name": "Car", "id": "car"},
                        {"name": "University", "id": "university"},
                        {"name": "Favourite Colour", "id": "favourite_colour"},
                        {"name": "Movie Genre", "id": "movie_genre"},
                    ],
                    page_size=15,
                    sort_action="native",
                    style_table={"overflowX": "auto"},
                    style_cell={
                        "fontFamily": "Segoe UI, Arial, sans-serif",
                        "fontSize": "13px",
                        "padding": "10px",
                        "textAlign": "left",
                        "whiteSpace": "normal",
                        "height": "auto",
                        "minWidth": "110px",
                    },
                    style_header={
                        "backgroundColor": "#f6f7f9",
                        "fontWeight": "700",
                        "border": "1px solid #e5e7eb",
                    },
                    style_data={"border": "1px solid #e5e7eb"},
                    style_data_conditional=[
                        {
                            "if": {"filter_query": "{donation_frequency} = Weekly"},
                            "backgroundColor": "#eef8f3",
                        },
                        {
                            "if": {"filter_query": "{donation_frequency} = Monthly"},
                            "backgroundColor": "#eef5fa",
                        },
                    ],
                ),
            ],
            className="panel table-panel",
        ),
        html.Div(
            [
                html.H2("Reading Notes"),
                html.Ul(
                    [
                        html.Li("The first chart shows the overall donor situation by donation frequency."),
                        html.Li("Relationship charts exclude Missing values by default so large missing groups do not dominate comparisons."),
                        html.Li("Movie genre is exploded because one donor can have several genres in one cell."),
                        html.Li("The final combination table keeps Missing values, because those combinations are still useful for ranking donor patterns."),
                    ]
                ),
            ],
            className="panel notes",
        ),
    ],
    className="shell",
)


def style_figure(fig):
    fig.update_layout(
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font={"family": "Segoe UI, Arial, sans-serif", "color": "#202124"},
        title={"font": {"size": 18}},
        margin={"l": 20, "r": 20, "t": 58, "b": 42},
        legend_title_text="Donation frequency",
    )
    fig.update_xaxes(gridcolor="#e5e7eb", zerolinecolor="#e5e7eb")
    fig.update_yaxes(gridcolor="#e5e7eb", zerolinecolor="#e5e7eb")
    return fig


def relationship_figure(data: pd.DataFrame, category: str, title: str, mode: str):
    y_value = "donors" if mode == "count" else "share"
    labels = {
        "donors": "Donors",
        "share": "Share within category",
        category: "",
    }
    hover_data = {"donors": True, "share": ":.1%"}
    if "total_donors" in data.columns:
        hover_data["total_donors"] = True

    fig = px.bar(
        data,
        x=y_value,
        y=category,
        color="donation_frequency",
        orientation="h",
        barmode="stack",
        category_orders={"donation_frequency": FREQUENCY_ORDER},
        color_discrete_map=FREQUENCY_COLORS,
        title=title,
        labels=labels,
        hover_data=hover_data,
    )
    if mode == "share":
        fig.update_xaxes(tickformat=".0%")
    return style_figure(fig)


def combination_ranking_figure(combo: pd.DataFrame):
    ranking = combo.copy()
    if ranking.empty:
        fig = px.bar(
            pd.DataFrame(columns=["combination", "donors", "donation_frequency"]),
            x="donors",
            y="combination",
            orientation="h",
            title="Top Donor Combination Ranking",
            labels={"donors": "Donors", "combination": ""},
        )
        return style_figure(fig)

    ranking["combination"] = ranking.apply(
        lambda row: (
            f"#{row['rank']} | {row['donation_frequency']} | "
            f"{row['car']} | {row['university']} | "
            f"{row['favourite_colour']} | {row['movie_genre']}"
        ),
        axis=1,
    )
    ranking = ranking.sort_values("rank", ascending=False)
    fig = px.bar(
        ranking,
        x="donors",
        y="combination",
        color="donation_frequency",
        orientation="h",
        text="donors",
        category_orders={"donation_frequency": FREQUENCY_ORDER},
        color_discrete_map=FREQUENCY_COLORS,
        title="Top Donor Combination Ranking",
        labels={"donors": "Donors in combination", "combination": ""},
        hover_data={
            "rank": True,
            "car": True,
            "university": True,
            "favourite_colour": True,
            "movie_genre": True,
            "combination": False,
        },
    )
    fig.update_layout(height=max(460, len(ranking) * 28), showlegend=True)
    return style_figure(fig)


def register_frequency_filter(prefix: str):
    buttons = ["All"] + FREQUENCY_ORDER

    @app.callback(
        Output(f"{prefix}-store", "data"),
        [Input(f"{prefix}-{button}", "n_clicks") for button in buttons],
        State(f"{prefix}-store", "data"),
        prevent_initial_call=True,
    )
    def update_frequency_store(*args):
        current = list(args[-1] or FREQUENCY_ORDER)
        triggered = ctx.triggered_id
        if not triggered:
            return current

        option = triggered.removeprefix(f"{prefix}-")
        if option == "All":
            return FREQUENCY_ORDER

        selected = set(current)
        if option in selected:
            selected.remove(option)
        else:
            selected.add(option)

        ordered = [frequency for frequency in FREQUENCY_ORDER if frequency in selected]
        return ordered or FREQUENCY_ORDER

    @app.callback(
        [Output(f"{prefix}-{button}", "className") for button in buttons],
        Input(f"{prefix}-store", "data"),
    )
    def update_frequency_styles(selected):
        selected = set(selected or FREQUENCY_ORDER)
        all_selected = selected == set(FREQUENCY_ORDER)
        classes = ["frequency-toggle is-active" if all_selected else "frequency-toggle"]
        classes.extend(
            [
                "frequency-toggle is-active"
                if frequency in selected
                else "frequency-toggle"
                for frequency in FREQUENCY_ORDER
            ]
        )
        return classes


for filter_prefix in [
    "donor-frequency-filter",
    "car-frequency-filter",
    "colour-frequency-filter",
    "university-frequency-filter",
    "genre-frequency-filter",
    "combo-frequency-filter",
]:
    register_frequency_filter(filter_prefix)


@app.callback(
    Output("donor-bar", "figure"),
    Output("car-chart", "figure"),
    Output("colour-chart", "figure"),
    Output("university-chart", "figure"),
    Output("genre-chart", "figure"),
    Output("combo-ranking", "figure"),
    Output("combo-table", "data"),
    Input("top-n", "value"),
    Input("chart-mode", "value"),
    Input("donor-frequency-filter-store", "data"),
    Input("car-frequency-filter-store", "data"),
    Input("colour-frequency-filter-store", "data"),
    Input("university-frequency-filter-store", "data"),
    Input("genre-frequency-filter-store", "data"),
    Input("combo-frequency-filter-store", "data"),
)
def update_charts(
    top_n: int,
    chart_mode: str,
    donor_frequencies: list[str],
    car_frequencies: list[str],
    colour_frequencies: list[str],
    university_frequencies: list[str],
    genre_frequencies: list[str],
    combo_frequencies: list[str],
):
    donor_filtered = filtered_by_frequency(df, donor_frequencies)
    donor_counts = (
        donor_filtered["donation_frequency"]
        .value_counts()
        .reindex(FREQUENCY_ORDER)
        .fillna(0)
        .astype(int)
        .reset_index()
    )
    donor_counts.columns = ["donation_frequency", "donors"]
    donor_fig = px.bar(
        donor_counts,
        x="donation_frequency",
        y="donors",
        color="donation_frequency",
        text="donors",
        category_orders={"donation_frequency": FREQUENCY_ORDER},
        color_discrete_map=FREQUENCY_COLORS,
        title="Overall Donor Situation by Donation Frequency",
        labels={"donation_frequency": "", "donors": "Donors"},
    )
    donor_fig.update_layout(showlegend=False)
    donor_fig = style_figure(donor_fig)

    car_fig = relationship_figure(
        top_category_table(filtered_by_frequency(df, car_frequencies), "car", top_n),
        "car",
        "Donation Frequency by Car Brand",
        chart_mode,
    )
    colour_fig = relationship_figure(
        top_category_table(
            filtered_by_frequency(df, colour_frequencies), "favourite_colour", top_n
        ),
        "favourite_colour",
        "Donation Frequency by Favourite Colour",
        chart_mode,
    )
    university_fig = relationship_figure(
        top_category_table(
            filtered_by_frequency(df, university_frequencies), "university", top_n
        ),
        "university",
        "Donation Frequency by University",
        chart_mode,
    )
    genre_fig = relationship_figure(
        top_category_table(
            genre_rows(filtered_by_frequency(df, genre_frequencies)),
            "movie_genre",
            top_n,
        ),
        "movie_genre",
        "Donation Frequency by Movie Genre",
        chart_mode,
    )

    combo_df = top_combinations(filtered_by_frequency(df, combo_frequencies), top_n * 2)
    combo_ranking_fig = combination_ranking_figure(combo_df)
    combo_data = combo_df.to_dict("records")

    return (
        donor_fig,
        car_fig,
        colour_fig,
        university_fig,
        genre_fig,
        combo_ranking_fig,
        combo_data,
    )


app.index_string = """
<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
        <style>
            * { box-sizing: border-box; }
            body {
                margin: 0;
                background: #f6f7f9;
                color: #202124;
                font-family: "Segoe UI", Arial, sans-serif;
            }
            .shell {
                width: min(1440px, 100%);
                margin: 0 auto;
                padding: 28px;
            }
            .header {
                margin-bottom: 18px;
            }
            h1 {
                margin: 0;
                font-size: 34px;
                line-height: 1.15;
                letter-spacing: 0;
            }
            h2 {
                margin: 0 0 12px;
                font-size: 18px;
            }
            p {
                margin: 8px 0 0;
                color: #667085;
            }
            label {
                display: block;
                margin-bottom: 10px;
                color: #667085;
                font-size: 13px;
                font-weight: 650;
            }
            .controls {
                display: grid;
                grid-template-columns: minmax(0, 1fr) 360px;
                gap: 16px;
                margin-bottom: 16px;
            }
            .control,
            .panel {
                background: #ffffff;
                border: 1px solid #e5e7eb;
                border-radius: 8px;
            }
            .control {
                padding: 16px;
            }
            .panel {
                min-height: 420px;
                padding: 10px;
                margin-bottom: 16px;
            }
            .chart-heading {
                display: grid;
                grid-template-columns: minmax(0, 1fr) 360px;
                gap: 16px;
                align-items: end;
                padding: 10px 12px 0;
            }
            .inline-filter {
                min-width: 0;
            }
            .frequency-toggle-group {
                display: flex;
                flex-wrap: wrap;
                gap: 8px;
            }
            .frequency-toggle {
                display: inline-flex;
                align-items: center;
                gap: 7px;
                min-height: 32px;
                padding: 5px 10px;
                border: 1px solid #d0d5dd;
                border-radius: 8px;
                background: #ffffff;
                color: #344054;
                font: inherit;
                font-size: 13px;
                line-height: 1;
                cursor: pointer;
            }
            .frequency-toggle::before {
                content: "";
                display: inline-block;
                width: 11px;
                height: 11px;
                border: 1.5px solid #98a2b3;
                border-radius: 50%;
                background: #ffffff;
            }
            .frequency-toggle.is-active {
                border-color: #2f6f9f;
                background: #eef5fa;
                color: #1f4f73;
                font-weight: 650;
            }
            .frequency-toggle.is-active::before {
                border-color: #2f6f9f;
                background: #2f6f9f;
                box-shadow: inset 0 0 0 3px #ffffff;
            }
            .two-col {
                display: grid;
                grid-template-columns: repeat(2, minmax(0, 1fr));
                gap: 16px;
            }
            .notes {
                min-height: auto;
                padding: 24px;
            }
            .table-panel {
                min-height: auto;
                padding: 20px;
            }
            .table-heading {
                display: grid;
                grid-template-columns: minmax(0, 1fr) 360px;
                gap: 20px;
                align-items: end;
                margin-bottom: 14px;
            }
            .table-heading p {
                margin: 0;
                max-width: 560px;
                text-align: right;
                font-size: 13px;
            }
            .notes ul {
                margin: 0 0 0 20px;
                padding: 0;
                color: #344054;
                line-height: 1.65;
            }
            @media (max-width: 900px) {
                .shell { padding: 18px; }
                .controls,
                .chart-heading,
                .table-heading,
                .two-col {
                    grid-template-columns: 1fr;
                }
            }
            @media (max-width: 560px) {
                h1 { font-size: 26px; }
            }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
"""


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8051))
    app.run(debug=False, host="0.0.0.0", port=port)
