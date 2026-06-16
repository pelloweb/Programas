import hashlib
import os
import json
from pathlib import Path

CONFIG_FILE = ".qwen_notebook_config.json"

def get_config_path(notes_folder: str) -> Path:
    return Path(notes_folder) / CONFIG_FILE

def hash_password(password: str, salt: bytes = None) -> tuple:
    if salt is None:
        salt = os.urandom(32)
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return salt, key

def save_password_hash(notes_folder: str, password: str):
    salt, key = hash_password(password)
    config = {"salt": salt.hex(), "hash": key.hex()}
    with open(get_config_path(notes_folder), 'w', encoding='utf-8') as f:
        json.dump(config, f)

def verify_password(notes_folder: str, password: str) -> bool:
    config_path = get_config_path(notes_folder)
    if not config_path.exists():
        return False
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        salt = bytes.fromhex(config["salt"])
        stored_hash = bytes.fromhex(config["hash"])
        _, new_key = hash_password(password, salt)
        return new_key == stored_hash
    except Exception:
        return False