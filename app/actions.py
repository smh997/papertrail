import uuid
import time

PENDING: dict[str, dict[str, tuple]] = {}
MAX_PENDING = 5
TTL_SECONDS = 15 * 60

def add_pending(user_id, tool_name, args):
    user_actions = PENDING.setdefault(user_id, {})
    for action_id, (_, _, created) in list(user_actions.items()):
        if time.monotonic() - created > TTL_SECONDS:
            user_actions.pop(action_id)
    if len(user_actions) >= MAX_PENDING:
        raise ValueError("Reached the pending-approval tool cap!")
    action_id = uuid.uuid4().hex
    user_actions[action_id] = (tool_name, args, time.monotonic())
    return action_id

def pop_pending(user_id, action_id):
    if user_id not in PENDING:
        raise KeyError("User has no pending action!")
    user_actions = PENDING[user_id]
    if action_id not in user_actions:
        raise KeyError("User has no such pending action!")
    tool_name, args, creation_time = user_actions.pop(action_id)
    if time.monotonic() - creation_time > TTL_SECONDS:
        raise KeyError("Action is expired. An expired action is not confirmable!")
    return (tool_name, args)