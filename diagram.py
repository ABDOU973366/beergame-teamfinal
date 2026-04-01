import matplotlib.pyplot as plt

from beergame  import round_to_day


def build_days_axis(history_values):
    return [round_to_day(i) for i in range(len(history_values))]


def make_readable_xticks(days):
    if not days:
        return [0, 5]

    max_day = days[-1]

    if max_day <= 50:
        step = 5
    elif max_day <= 100:
        step = 10
    elif max_day <= 200:
        step = 20
    else:
        step = 25

    xticks = list(range(0, max_day + 1, step))
    if xticks[-1] != max_day:
        xticks.append(max_day)

    return xticks


def prepare_chart_axis(ax, days, all_values):
    if len(days) <= 1:
        ax.set_xlim(0, 5)
        ax.set_xticks([0, 5])
    else:
        ax.set_xlim(0, days[-1])
        ax.set_xticks(make_readable_xticks(days))

    y_min = min(all_values)
    y_max = max(all_values)

    if y_min == y_max:
        ax.set_ylim(y_min - 1, y_max + 1)
    else:
        margin = max(1, (y_max - y_min) * 0.1)
        ax.set_ylim(y_min - margin, y_max + margin)

    ax.grid(True, linestyle="--", alpha=0.35)
    ax.tick_params(axis="x", labelrotation=45)
    ax.tick_params(axis="both", labelsize=10)


def style_chart(ax, title, ylabel):
    ax.set_title(title, fontsize=15)
    ax.set_xlabel("Tage")
    ax.set_ylabel(ylabel)
    ax.legend()


def draw_inventory_chart(players_state):
    y1 = players_state["retailer"]["history_inventory"]
    y2 = players_state["wholesaler"]["history_inventory"]
    y3 = players_state["distributor"]["history_inventory"]
    y4 = players_state["factory"]["history_inventory"]

    days = build_days_axis(y1)
    all_values = y1 + y2 + y3 + y4

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(days, y1, label="Einzelhändler", linewidth=2)
    ax.plot(days, y2, label="Großhändler", linewidth=2)
    ax.plot(days, y3, label="Distributor", linewidth=2)
    ax.plot(days, y4, label="Fabrik", linewidth=2)

    prepare_chart_axis(ax, days, all_values)
    style_chart(ax, "Lagerbestand ab Spielbeginn", "Lagerbestand")
    fig.tight_layout()
    return fig


def draw_cost_chart(players_state):
    y1 = players_state["retailer"]["history_cost"]
    y2 = players_state["wholesaler"]["history_cost"]
    y3 = players_state["distributor"]["history_cost"]
    y4 = players_state["factory"]["history_cost"]

    days = build_days_axis(y1)
    all_values = y1 + y2 + y3 + y4

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(days, y1, label="Einzelhändler", linewidth=2)
    ax.plot(days, y2, label="Großhändler", linewidth=2)
    ax.plot(days, y3, label="Distributor", linewidth=2)
    ax.plot(days, y4, label="Fabrik", linewidth=2)

    prepare_chart_axis(ax, days, all_values)
    style_chart(ax, "Gesamtkosten ab Spielbeginn", "Kosten")
    fig.tight_layout()
    return fig


def draw_backlog_chart(players_state):
    y1 = players_state["retailer"]["history_backlog"]
    y2 = players_state["wholesaler"]["history_backlog"]
    y3 = players_state["distributor"]["history_backlog"]
    y4 = players_state["factory"]["history_backlog"]

    days = build_days_axis(y1)
    all_values = y1 + y2 + y3 + y4

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(days, y1, label="Einzelhändler", linewidth=2)
    ax.plot(days, y2, label="Großhändler", linewidth=2)
    ax.plot(days, y3, label="Distributor", linewidth=2)
    ax.plot(days, y4, label="Fabrik", linewidth=2)

    prepare_chart_axis(ax, days, all_values)
    style_chart(ax, "Rückstand ab Spielbeginn", "Rückstand")
    fig.tight_layout()
    return fig