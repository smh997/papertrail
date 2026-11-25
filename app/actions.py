import uuid

PENDING: dict[str, dict[str, tuple]] = {}
MAX_PENDING = 5

def add_pending(user_id, tool_name, args):
    user_actions = PENDING.setdefault(user_id, {})
    if len(user_actions) >= MAX_PENDING:
        raise ValueError("Reached the pending-approval tool cap!")
    action_id = uuid.uuid4().hex
    user_actions[action_id] = (tool_name, args)
    return action_id

def pop_pending(user_id, action_id):
    if user_id not in PENDING:
        raise KeyError("User has no pending action!")
    user_actions = PENDING[user_id]
    if action_id not in user_actions:
        raise KeyError("User has no such pending action!")
    return user_actions.pop(action_id)