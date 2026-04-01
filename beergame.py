
import random
from config import MAX_DELAY_DAYS, MIN_DELAY_DAYS


def customer_demand():
    
    return random.randint(50, 1000)


def random_delay():
    
    return random.randint(MIN_DELAY_DAYS, MAX_DELAY_DAYS)


def days_to_seconds(days):
  
    return days / 2.0


def round_to_day(index):
    """
    round index -> day label
    """
    return index * 5


def play_step(inventory, backlog, cost, demand_qty, incoming_qty):
  
    inventory += incoming_qty

    total_need = demand_qty + backlog
    shipped = min(inventory, total_need)

    inventory -= shipped
    backlog = total_need - shipped

    # simple cost formula
    cost += inventory * 0.5 + backlog * 1.0

    return {
        "inventory": inventory,
        "backlog": backlog,
        "cost": cost,
        "shipped": shipped,
    }