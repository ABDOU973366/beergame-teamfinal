import time

from config import MAX_ROUNDS, ROLES
from dababase import db_cursor
from beergame import customer_demand, days_to_seconds, play_step, random_delay


def create_room_if_not_exists(room_id):
    with db_cursor(commit=True) as (_, cur):
        cur.execute("""
            INSERT INTO rooms (room_id, round_num, customer, processing, is_initialized)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (room_id) DO NOTHING
        """, (room_id, 1, customer_demand(), 0, 0))


def get_room(room_id):
    with db_cursor() as (_, cur):
        cur.execute("""
            SELECT room_id, round_num, customer, processing, is_initialized
            FROM rooms
            WHERE room_id = %s
        """, (room_id,))
        row = cur.fetchone()

    if not row:
        return None

    return {
        "room_id": row[0],
        "round": row[1],
        "customer": row[2],
        "processing": row[3],
        "is_initialized": row[4],
    }


def get_players(room_id):
    with db_cursor() as (_, cur):
        cur.execute("""
            SELECT role, name, start_inventory, inventory, backlog, cost
            FROM players
            WHERE room_id = %s
        """, (room_id,))
        rows = cur.fetchall()

    result = {}
    for role, name, start_inventory, inventory, backlog, cost in rows:
        result[role] = {
            "name": name,
            "start_inventory": start_inventory,
            "inventory": inventory,
            "backlog": backlog,
            "cost": cost,
        }
    return result


def join_room(room_id, role, name):
    try:
        with db_cursor(commit=True) as (_, cur):
            cur.execute("""
                INSERT INTO players (room_id, role, name, start_inventory, inventory, backlog, cost)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (room_id, role, name, None, 0, 0, 0.0))
        return True
    except Exception:
        return False


def set_player_start_inventory(room_id, role, start_inventory):
    with db_cursor(commit=True) as (_, cur):
        cur.execute("""
            UPDATE players
            SET start_inventory = %s
            WHERE room_id = %s AND role = %s
        """, (int(start_inventory), room_id, role))


def get_player_start_inventory(room_id, role):
    with db_cursor() as (_, cur):
        cur.execute("""
            SELECT start_inventory
            FROM players
            WHERE room_id = %s AND role = %s
        """, (room_id, role))
        row = cur.fetchone()

    return row[0] if row else None


def room_is_ready_to_start(room_id):
    players = get_players(room_id)

    if len(players) != 4:
        return False

    for role in ROLES:
        if role not in players:
            return False
        if players[role]["start_inventory"] is None:
            return False

    return True


def add_initial_shipments(room_id):
    now = time.time()

    with db_cursor(commit=True) as (_, cur):
        for role in ROLES:
            for _ in range(2):
                cur.execute("""
                    INSERT INTO shipments (room_id, target_role, qty, arrival_time)
                    VALUES (%s, %s, %s, %s)
                """, (
                    room_id,
                    role,
                    4,
                    now + days_to_seconds(random_delay()),
                ))


def insert_round_zero_history(room_id):
    players = get_players(room_id)

    with db_cursor(commit=True) as (_, cur):
        for role in ROLES:
            p = players[role]
            cur.execute("""
                INSERT INTO history (room_id, round_num, role, inventory, backlog, cost)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (room_id, round_num, role) DO NOTHING
            """, (
                room_id,
                0,
                role,
                p["inventory"],
                p["backlog"],
                p["cost"],
            ))


def initialize_game_if_ready(room_id):
    room = get_room(room_id)
    if not room:
        return

    if room["is_initialized"] == 1:
        return

    if not room_is_ready_to_start(room_id):
        return

    players = get_players(room_id)

    with db_cursor(commit=True) as (_, cur):
        for role in ROLES:
            start_inventory = int(players[role]["start_inventory"])
            cur.execute("""
                UPDATE players
                SET inventory = %s, backlog = 0, cost = 0
                WHERE room_id = %s AND role = %s
            """, (start_inventory, room_id, role))

        cur.execute("""
            UPDATE rooms
            SET is_initialized = 1
            WHERE room_id = %s
        """, (room_id,))

    add_initial_shipments(room_id)
    insert_round_zero_history(room_id)


def get_orders(room_id, round_num):
    with db_cursor() as (_, cur):
        cur.execute("""
            SELECT role, qty
            FROM orders
            WHERE room_id = %s AND round_num = %s
        """, (room_id, round_num))
        rows = cur.fetchall()

    return {role: qty for role, qty in rows}


def send_order(room_id, round_num, role, qty):
    with db_cursor(commit=True) as (_, cur):
        cur.execute("""
            INSERT INTO orders (room_id, round_num, role, qty)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (room_id, round_num, role)
            DO UPDATE SET qty = EXCLUDED.qty
        """, (room_id, round_num, role, int(qty)))


def set_visible_order(room_id, round_num, role, qty):
    with db_cursor(commit=True) as (_, cur):
        cur.execute("""
            INSERT INTO visible_orders (room_id, round_num, role, qty)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (room_id, round_num, role)
            DO UPDATE SET qty = EXCLUDED.qty
        """, (room_id, round_num, role, int(qty)))


def get_visible_orders(room_id, round_num):
    with db_cursor() as (_, cur):
        cur.execute("""
            SELECT role, qty
            FROM visible_orders
            WHERE room_id = %s AND round_num = %s
        """, (room_id, round_num))
        rows = cur.fetchall()

    return {role: qty for role, qty in rows}


def get_pending_arrived_shipments_qty(room_id, role):
    now = time.time()

    with db_cursor() as (_, cur):
        cur.execute("""
            SELECT COALESCE(SUM(qty), 0)
            FROM shipments
            WHERE room_id = %s AND target_role = %s AND arrival_time <= %s
        """, (room_id, role, now))
        row = cur.fetchone()

    return int(row[0] or 0)


def get_history_for_charts(room_id):
    with db_cursor() as (_, cur):
        cur.execute("""
            SELECT round_num, role, inventory, backlog, cost
            FROM history
            WHERE room_id = %s
            ORDER BY round_num ASC
        """, (room_id,))
        rows = cur.fetchall()

    result = {
        role: {
            "history_inventory": [],
            "history_backlog": [],
            "history_cost": [],
        }
        for role in ROLES
    }

    for _, role, inventory, backlog, cost in rows:
        result[role]["history_inventory"].append(inventory)
        result[role]["history_backlog"].append(backlog)
        result[role]["history_cost"].append(cost)

    return result


def reset_room(room_id):
    with db_cursor(commit=True) as (_, cur):
        cur.execute("DELETE FROM players WHERE room_id = %s", (room_id,))
        cur.execute("DELETE FROM orders WHERE room_id = %s", (room_id,))
        cur.execute("DELETE FROM shipments WHERE room_id = %s", (room_id,))
        cur.execute("DELETE FROM visible_orders WHERE room_id = %s", (room_id,))
        cur.execute("DELETE FROM history WHERE room_id = %s", (room_id,))

        cur.execute("""
            INSERT INTO rooms (room_id, round_num, customer, processing, is_initialized)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (room_id)
            DO UPDATE SET
                round_num = EXCLUDED.round_num,
                customer = EXCLUDED.customer,
                processing = EXCLUDED.processing,
                is_initialized = EXCLUDED.is_initialized
        """, (room_id, 1, customer_demand(), 0, 0))


def process_round_if_ready(room_id):
    """
    Processes one round exactly once.
    Uses row locking and a single transaction to avoid duplicate processing.
    """
    with db_cursor(commit=True) as (_, cur):
        cur.execute("""
            SELECT room_id, round_num, customer, processing, is_initialized
            FROM rooms
            WHERE room_id = %s
            FOR UPDATE
        """, (room_id,))
        room_row = cur.fetchone()

        if not room_row:
            return False

        _, round_num, customer, processing, is_initialized = room_row

        if is_initialized != 1:
            return False

        if processing == 1:
            return False

        cur.execute("""
            UPDATE rooms
            SET processing = 1
            WHERE room_id = %s
        """, (room_id,))

        cur.execute("""
            SELECT role, qty
            FROM orders
            WHERE room_id = %s AND round_num = %s
        """, (room_id, round_num))
        order_rows = cur.fetchall()
        orders = {role: qty for role, qty in order_rows}

        if len(orders) < 4 or not all(role in orders for role in ROLES):
            cur.execute("""
                UPDATE rooms
                SET processing = 0
                WHERE room_id = %s
            """, (room_id,))
            return False

        cur.execute("""
            SELECT role, inventory, backlog, cost
            FROM players
            WHERE room_id = %s
        """, (room_id,))
        player_rows = cur.fetchall()

        players = {
            role: {
                "inventory": inventory,
                "backlog": backlog,
                "cost": cost
            }
            for role, inventory, backlog, cost in player_rows
        }

        now = time.time()

        incoming = {}
        for role in ROLES:
            cur.execute("""
                SELECT id, qty
                FROM shipments
                WHERE room_id = %s AND target_role = %s AND arrival_time <= %s
            """, (room_id, role, now))
            rows = cur.fetchall()

            incoming[role] = sum(qty for _, qty in rows)

            if rows:
                ids = [row[0] for row in rows]
                cur.execute("""
                    DELETE FROM shipments
                    WHERE id = ANY(%s)
                """, (ids,))

        retailer_result = play_step(
            players["retailer"]["inventory"],
            players["retailer"]["backlog"],
            players["retailer"]["cost"],
            customer,
            incoming["retailer"]
        )

        wholesaler_result = play_step(
            players["wholesaler"]["inventory"],
            players["wholesaler"]["backlog"],
            players["wholesaler"]["cost"],
            orders["retailer"],
            incoming["wholesaler"]
        )

        distributor_result = play_step(
            players["distributor"]["inventory"],
            players["distributor"]["backlog"],
            players["distributor"]["cost"],
            orders["wholesaler"],
            incoming["distributor"]
        )

        factory_result = play_step(
            players["factory"]["inventory"],
            players["factory"]["backlog"],
            players["factory"]["cost"],
            orders["distributor"],
            incoming["factory"]
        )

        results = {
            "retailer": retailer_result,
            "wholesaler": wholesaler_result,
            "distributor": distributor_result,
            "factory": factory_result,
        }

        for role in ROLES:
            r = results[role]
            cur.execute("""
                UPDATE players
                SET inventory = %s, backlog = %s, cost = %s
                WHERE room_id = %s AND role = %s
            """, (
                r["inventory"],
                r["backlog"],
                r["cost"],
                room_id,
                role,
            ))

        shipment_map = [
            ("retailer", wholesaler_result["shipped"]),
            ("wholesaler", distributor_result["shipped"]),
            ("distributor", factory_result["shipped"]),
            ("factory", orders["factory"]),
        ]

        for target_role, qty in shipment_map:
            arrival_time = time.time() + days_to_seconds(random_delay())
            cur.execute("""
                INSERT INTO shipments (room_id, target_role, qty, arrival_time)
                VALUES (%s, %s, %s, %s)
            """, (room_id, target_role, int(qty), arrival_time))

        for role in ROLES:
            r = results[role]
            cur.execute("""
                INSERT INTO history (room_id, round_num, role, inventory, backlog, cost)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (room_id, round_num, role)
                DO UPDATE SET
                    inventory = EXCLUDED.inventory,
                    backlog = EXCLUDED.backlog,
                    cost = EXCLUDED.cost
            """, (
                room_id,
                round_num,
                role,
                r["inventory"],
                r["backlog"],
                r["cost"],
            ))

        cur.execute("""
            DELETE FROM visible_orders
            WHERE room_id = %s AND round_num = %s
        """, (room_id, round_num))

        if round_num < MAX_ROUNDS:
            cur.execute("""
                UPDATE rooms
                SET round_num = %s,
                    customer = %s,
                    processing = 0
                WHERE room_id = %s
            """, (round_num + 1, customer_demand(), room_id))
        else:
            cur.execute("""
                UPDATE rooms
                SET processing = 0
                WHERE room_id = %s
            """, (room_id,))

    return True


def get_role_status(room, current_orders, visible_orders, my_role):
    if my_role == "retailer":
        return {
            "can_play": True,
            "label": "Kundennachfrage",
            "value": room["customer"],
        }

    if my_role == "wholesaler":
        value = visible_orders.get("wholesaler")
        return {
            "can_play": ("retailer" in current_orders) and (value is not None),
            "label": "Bestellung vom Einzelhändler",
            "value": value,
        }

    if my_role == "distributor":
        value = visible_orders.get("distributor")
        return {
            "can_play": ("wholesaler" in current_orders) and (value is not None),
            "label": "Bestellung vom Großhändler",
            "value": value,
        }

    value = visible_orders.get("factory")
    return {
        "can_play": ("distributor" in current_orders) and (value is not None),
        "label": "Bestellung vom Distributor",
        "value": value,
    }