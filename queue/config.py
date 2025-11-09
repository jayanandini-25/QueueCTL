from .db import set_config_db, get_config

def set_config(db_path, key, value):
    set_config_db(db_path, key, value)

def get_config_value(db_path, key, default=None):
    return get_config(db_path, key, default)
