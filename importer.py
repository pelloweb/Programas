import shutil
from pathlib import Path

def importar_notas(ruta_origen: str, ruta_destino: str, parent=None) -> dict:
    origen = Path(ruta_origen)
    destino = Path(ruta_destino)
    resultado = {'exitosos': 0, 'fallidos': 0, 'omitos': 0, 'errores': []}
    
    if not origen.exists():
        resultado['errores'].append(f"La carpeta origen no existe: {origen}")
        return resultado
    
    archivos = list(origen.rglob('*.txt'))
    if not archivos:
        resultado['errores'].append("No se encontraron archivos .txt.")
        return resultado
    
    for archivo_origen in archivos:
        try:
            ruta_relativa = archivo_origen.relative_to(origen)
            partes_limpias = [parte.strip() for parte in ruta_relativa.parts]
            ruta_relativa_limpia = Path(*partes_limpias)
            archivo_destino = destino / ruta_relativa_limpia
            
            archivo_destino.parent.mkdir(parents=True, exist_ok=True)
            
            if archivo_destino.exists():
                resultado['omitos'] += 1
                continue
            
            shutil.copy2(str(archivo_origen), str(archivo_destino))
            resultado['exitosos'] += 1
        except Exception as e:
            resultado['fallidos'] += 1
            resultado['errores'].append(f"{archivo_origen.name}: {str(e)}")
    
    return resultado