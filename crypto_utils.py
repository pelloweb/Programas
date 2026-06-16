import os
import re
import json
import base64
from config import PASSWORD_CONFIG
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def validar_password(password: str) -> list:
    errores = []
    if len(password) < PASSWORD_CONFIG['min_length']:
        errores.append(f"Mínimo {PASSWORD_CONFIG['min_length']} caracteres")
    if len(password) > PASSWORD_CONFIG['max_length']:
        errores.append(f"Máximo {PASSWORD_CONFIG['max_length']} caracteres")
    if PASSWORD_CONFIG['require_uppercase'] and not re.search(r'[A-Z]', password):
        errores.append("Requiere al menos una mayúscula")
    if PASSWORD_CONFIG['require_lowercase'] and not re.search(r'[a-z]', password):
        errores.append("Requiere al menos una minúscula")
    if PASSWORD_CONFIG['require_numbers'] and not re.search(r'\d', password):
        errores.append("Requiere al menos un número")
    if PASSWORD_CONFIG['require_symbols'] and not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        errores.append("Requiere al menos un símbolo")
    return errores

def calcular_fortaleza(password: str) -> int:
    score = 0
    if len(password) >= 8: score += 1
    if len(password) >= 12: score += 1
    if re.search(r'[A-Z]', password) and re.search(r'[a-z]', password): score += 1
    if re.search(r'\d', password): score += 1
    if re.search(r'[!@#$%^&*(),.?":{}|<>]', password): score += 1
    return min(score, 4)

def _derivar_clave(password: str, salt: bytes) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=480000)
    return kdf.derive(password.encode('utf-8'))

def cifrar_archivo(ruta_archivo: str, contenido: str, password: str):
    salt = os.urandom(16)
    nonce = os.urandom(12)
    key = _derivar_clave(password, salt)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, contenido.encode('utf-8'), None)
    data = {
        "salt": base64.b64encode(salt).decode('utf-8'),
        "nonce": base64.b64encode(nonce).decode('utf-8'),
        "ciphertext": base64.b64encode(ciphertext).decode('utf-8')
    }
    with open(ruta_archivo, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def descifrar_archivo(ruta_archivo: str, password: str) -> str:
    with open(ruta_archivo, 'r', encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("El archivo no tiene el formato cifrado correcto.")
    salt = base64.b64decode(data["salt"])
    nonce = base64.b64decode(data["nonce"])
    ciphertext = base64.b64decode(data["ciphertext"])
    key = _derivar_clave(password, salt)
    aesgcm = AESGCM(key)
    try:
        plaintext = aesgcm.decrypt(nonce, ciphertext, None)
        return plaintext.decode('utf-8')
    except Exception:
        raise ValueError("Contraseña incorrecta o archivo dañado.")

def es_archivo_cifrado(ruta_archivo: str) -> bool:
    try:
        with open(ruta_archivo, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return False
        return "salt" in data and "nonce" in data and "ciphertext" in data
    except Exception:
        return False