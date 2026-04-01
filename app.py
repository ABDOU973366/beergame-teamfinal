import matplotlib.pyplot as plt
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from diagram import draw_backlog_chart, draw_cost_chart, draw_inventory_chart
from config import AUTO_REFRESH_MS, MAX_ROUNDS, ROLES
from dababase import create_tables, test_db_connection
from services import (
    create_room_if_not_exists,
    get_history_for_charts,
    get_orders,
    get_pending_arrived_shipments_qty,
    get_player_start_inventory,
    get_players,
    get_role_status,
    get_room,
    get_visible_orders,
    initialize_game_if_ready,
    join_room,
    process_round_if_ready,
    reset_room,
    send_order,
    set_player_start_inventory,
    set_visible_order,
)

st.set_page_config(page_title="Beer Game", layout="wide")
create_tables()

st.markdown(
    """
    <h1 style='text-align: center; font-size: 46px;'>🍺 Beer Game</h1>
    <h3 style='text-align: center; color: gray; font-weight: normal;'>
        Entwicklung einer Simulationsumgebung basierend auf dem MIT Beer Game
    </h3>
    """,
    unsafe_allow_html=True
)

if "my_name" not in st.session_state:
    st.session_state.my_name = ""

if "my_role" not in st.session_state:
    st.session_state.my_role = None

if "last_room_id" not in st.session_state:
    st.session_state.last_room_id = None

room_id = st.sidebar.text_input("Raum-ID", "room1").strip()

if st.sidebar.button("Test DB Connection"):
    ok, message = test_db_connection()
    if ok:
        st.sidebar.success(message)
    else:
        st.sidebar.error(message)

if room_id and st.session_state.last_room_id != room_id:
    create_room_if_not_exists(room_id)
    st.session_state.last_room_id = room_id

room = get_room(room_id) if room_id else None
players = get_players(room_id) if room_id else {}

if room and room["round"] < MAX_ROUNDS:
    st_autorefresh(interval=AUTO_REFRESH_MS, key="beer_auto_refresh")

st.sidebar.write("## Spieler im Raum")
for role_name in ROLES:
    info = players.get(role_name)
    shown_name = info["name"] if info else "---"
    st.sidebar.write(f"*{role_name}*: {shown_name}")

if st.sidebar.button("Raum zurücksetzen"):
    reset_room(room_id)
    st.session_state.my_name = ""
    st.session_state.my_role = None
    st.rerun()

left_col, right_col = st.columns(2)

with left_col:
    st.subheader("Raum beitreten")

    name_input = st.text_input("Dein Name", value=st.session_state.my_name)
    role_input = st.selectbox("Wähle deine Rolle", ROLES)

    if st.button("Beitreten"):
        if not room_id:
            st.error("Bitte eine Raum-ID eingeben.")
        elif not name_input.strip():
            st.error("Bitte deinen Namen eingeben.")
        else:
            ok = join_room(room_id, role_input, name_input.strip())
            if ok:
                st.session_state.my_name = name_input.strip()
                st.session_state.my_role = role_input
                initialize_game_if_ready(room_id)
                st.rerun()
            else:
                st.error("Diese Rolle ist bereits vergeben.")

with right_col:
    st.subheader("Raumstatus")

    if room:
        if room["is_initialized"] == 0:
            joined_count = len(players)
            saved_count = sum(
                1 for role in ROLES
                if role in players and players[role]["start_inventory"] is not None
            )

            st.write(f"*Spieler beigetreten:* {joined_count}/4")
            st.write(f"*Anfangsbestände gespeichert:* {saved_count}/4")
            st.write("*Reihenfolge:* Retailer → Wholesaler → Distributor → Factory")
            st.info(
                "Das Spiel startet erst, wenn alle vier Rollen beigetreten sind "
                "und ihren Anfangsbestand gespeichert haben."
            )
        else:
            current_orders = get_orders(room_id, room["round"])
            game_finished = room["round"] >= MAX_ROUNDS and len(current_orders) == 4

            st.write(f"*Aktuelle Runde:* {room['round']}")
            st.write(f"*Bestellungen gesendet:* {len(current_orders)}/4")
            st.write("*Reihenfolge:* Retailer → Wholesaler → Distributor → Factory")
            st.write(f"*Maximale Rundenzahl:* {MAX_ROUNDS}")

            if st.session_state.my_role == "retailer" and not game_finished:
                st.write(f"*Kundennachfrage:* {room['customer']}")

            if game_finished:
                st.success("Das Spiel ist beendet.")

            for role_name in ROLES:
                status = "✅" if role_name in current_orders else "⏳"
                st.write(f"{role_name}: {status}")
    else:
        st.info("Kein Raum gefunden.")

if st.session_state.my_role and room:
    my_role = st.session_state.my_role

    st.markdown("---")
    st.subheader(f"Meine Rolle: {my_role}")

    if room["is_initialized"] == 0:
        my_start_inventory = get_player_start_inventory(room_id, my_role)

        if my_start_inventory is None:
            start_value = st.number_input(
                "Dein Anfangsbestand",
                min_value=0,
                value=12,
                step=1,
                key=f"start_{my_role}"
            )

            if st.button("Anfangsbestand speichern"):
                set_player_start_inventory(room_id, my_role, start_value)
                initialize_game_if_ready(room_id)
                st.rerun()
        else:
            st.success(f"Dein Anfangsbestand wurde gespeichert: {my_start_inventory}")

        st.info("Jeder Spieler legt nur seinen eigenen Anfangsbestand fest.")

    else:
        room = get_room(room_id)
        players = get_players(room_id)
        current_orders = get_orders(room_id, room["round"])
        visible_orders = get_visible_orders(room_id, room["round"])

        game_finished = room["round"] >= MAX_ROUNDS and len(current_orders) == 4
        already_sent = my_role in current_orders
        me = players[my_role]
        role_status = get_role_status(room, current_orders, visible_orders, my_role)
        incoming_qty = get_pending_arrived_shipments_qty(room_id, my_role)

        c1, c2, c3 = st.columns(3)
        c1.metric("Lagerbestand", me["inventory"])
        c2.metric("Rückstand", me["backlog"])
        c3.metric("Gesamtkosten", f"{me['cost']:.1f}")

        st.caption("Tag 0 zeigt den Anfangsbestand vor Beginn der ersten Runde.")

        c4, c5 = st.columns(2)

        if game_finished or already_sent:
            c4.info("Aktuelle Bestellung: None")
        else:
            if role_status["can_play"]:
                c4.info(f"{role_status['label']}: {role_status['value']}")
            else:
                c4.warning("Du musst warten, bis du an der Reihe bist.")

        c5.info(f"Eingehende Lieferung: {incoming_qty}")

        if game_finished:
            st.success("Das Spiel ist abgeschlossen.")
        else:
            st.write("### Bestellung senden")

            if already_sent:
                st.success("Deine Bestellung wurde bereits gesendet.")
            else:
                if role_status["can_play"]:
                    qty = st.number_input(
                        "Bestellmenge",
                        min_value=0,
                        value=5,
                        step=1,
                        key=f"qty_{my_role}_{room['round']}"
                    )

                    if st.button("Bestellung absenden"):
                        send_order(room_id, room["round"], my_role, qty)

                        if my_role == "retailer":
                            set_visible_order(room_id, room["round"], "wholesaler", qty)
                        elif my_role == "wholesaler":
                            set_visible_order(room_id, room["round"], "distributor", qty)
                        elif my_role == "distributor":
                            set_visible_order(room_id, room["round"], "factory", qty)

                        process_round_if_ready(room_id)
                        st.rerun()
                else:
                    st.info("Noch nicht an der Reihe. Bitte warten.")

        current_orders = get_orders(room_id, room["round"])
        if not game_finished and len(current_orders) == 4:
            process_round_if_ready(room_id)
            st.rerun()

        show_charts = st.checkbox("Diagramme anzeigen", value=False, key="show_charts")

        if show_charts:
            players_state = get_history_for_charts(room_id)

            st.markdown("---")
            st.subheader("Diagramme")

            st.markdown("### Lagerbestandsdiagramm")
            fig = draw_inventory_chart(players_state)
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

            st.markdown("### Kostendiagramm")
            fig = draw_cost_chart(players_state)
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

            st.markdown("### Rückstandsdiagramm")
            fig = draw_backlog_chart(players_state)
            st.pyplot(fig, use_container_width=True)
            plt.close(fig)

else:
    st.info("Bitte zuerst einem Raum beitreten, um zu spielen.")