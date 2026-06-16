import sys
import os
import shutil
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTreeWidget, QTreeWidgetItem, QTextEdit, QPushButton,
    QFileDialog, QMessageBox, QInputDialog, QLineEdit,
    QProgressBar, QLabel, QDialog, QSplitter, QHeaderView, QMenu
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QShortcut, QKeySequence

from config import FONT_SIZES, COLORS
from crypto_utils import es_archivo_cifrado, descifrar_archivo, cifrar_archivo
from importer import importar_notas
from password_manager import save_password_hash, verify_password, get_config_path


class DialogoProgreso(QDialog):
    def __init__(self, titulo, mensaje, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setMinimumWidth(400)
        self.setModal(True)
        layout = QVBoxLayout()
        self.label = QLabel(mensaje)
        layout.addWidget(self.label)
        self.barra = QProgressBar()
        self.barra.setRange(0, 0)
        layout.addWidget(self.barra)
        self.setLayout(layout)


class DialogoInicioSesion(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Qwen Notebook - Inicio de Sesión")
        self.setMinimumWidth(450)
        self.setModal(True)
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Se ha detectado una configuración anterior.\n¿Qué deseas hacer?"))
        layout.addSpacing(10)
        self.btn_continuar = QPushButton("Continuar con la contraseña anterior")
        self.btn_continuar.setMinimumHeight(45)
        self.btn_cambiar = QPushButton("Cambiar la contraseña maestra")
        self.btn_cambiar.setMinimumHeight(45)
        self.btn_cancelar = QPushButton("Cancelar")
        self.btn_cancelar.setMinimumHeight(40)
        layout.addWidget(self.btn_continuar)
        layout.addWidget(self.btn_cambiar)
        layout.addWidget(self.btn_cancelar)
        self.setLayout(layout)
        self.btn_continuar.clicked.connect(lambda: self.done(1))
        self.btn_cambiar.clicked.connect(lambda: self.done(2))
        self.btn_cancelar.clicked.connect(self.reject)


class NotaRapidaPC(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Qwen Notebook v1.0")
        self.setGeometry(100, 100, 1300, 850)
        self.carpeta_notas = ""
        self.password_maestra = ""
        self.archivo_actual = None
        self.modificado = False
        self.nota_en_portapapeles = None
        self.modo_portapapeles = None
        self.color_texto_normal = QColor("#000000")
        self.color_texto_cifrado = QColor("#8B0000")
        self.color_texto_carpeta = QColor("#1E90FF")
        self.color_cortado = QColor("#FF4500")
        self.color_copiado = QColor("#1E90FF")
        self.init_ui()
        self.configuracion_inicial()

    def init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout_principal = QVBoxLayout(central)
        layout_principal.addWidget(splitter)

        panel_izq = QWidget()
        layout_izq = QVBoxLayout(panel_izq)
        for texto, metodo in [("➕ Nueva Nota", self.nueva_nota), 
                              (" Importar Notas", self.importar_desde_otra_carpeta),
                              ("🔄 Refrescar", self.construir_arbol)]:
            btn = QPushButton(texto)
            btn.setMinimumHeight(45)
            btn.clicked.connect(metodo)
            layout_izq.addWidget(btn)

        btn_salir = QPushButton("🚪 Salir del Programa")
        btn_salir.setMinimumHeight(45)
        btn_salir.setStyleSheet("QPushButton { background-color: #DC143C; color: white; font-weight: bold; } QPushButton:hover { background-color: #B22222; }")
        btn_salir.clicked.connect(self.salir_programa)
        layout_izq.addWidget(btn_salir)

        self.arbol = QTreeWidget()
        self.arbol.setHeaderLabels(["Notas y Carpetas"])
        self.arbol.itemClicked.connect(self.cargar_nota)
        self.arbol.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.arbol.customContextMenuRequested.connect(self.menu_contextual_arbol)
        self.arbol.setMinimumWidth(350)
        self.arbol.setStyleSheet("""
            QTreeWidget { background-color: #FFFFFF; color: #000000; font-size: 12pt; border: 1px solid #888888; }
            QTreeWidget::item { padding: 4px; }
            QTreeWidget::item:selected { background-color: #4B0082; color: #FFFFFF; }
            QTreeWidget::item:hover { background-color: #E6E6FA; }
        """)
        layout_izq.addWidget(self.arbol)
        splitter.addWidget(panel_izq)

        panel_der = QWidget()
        layout_der = QVBoxLayout(panel_der)
        controles = QHBoxLayout()
        for texto, metodo in [("💾 Guardar", self.guardar_nota), 
                              (" Cifrar Nota", self.cifrar_nota_actual),
                              ("🔓 Descifrar", self.descifrar_nota_actual)]:
            btn = QPushButton(texto)
            btn.setMinimumHeight(40)
            btn.clicked.connect(metodo)
            controles.addWidget(btn)
        layout_der.addLayout(controles)

        tamanos = QHBoxLayout()
        for nombre, tamaño in FONT_SIZES.items():
            btn = QPushButton(nombre.capitalize())
            btn.setMinimumHeight(40)
            btn.clicked.connect(lambda checked, t=tamaño: self.cambiar_tamano_fuente(t))
            tamanos.addWidget(btn)
        layout_der.addLayout(tamanos)

        self.editor = QTextEdit()
        self.editor.setFontPointSize(FONT_SIZES['mediana'])
        self.editor.textChanged.connect(self.marcar_modificado)
        layout_der.addWidget(self.editor)

        self.barra_estado = QLabel("Listo")
        self.barra_estado.setStyleSheet("QLabel { padding: 5px; background-color: #2d2d2d; color: #FFFFFF; font-size: 10pt; }")
        layout_der.addWidget(self.barra_estado)
        splitter.addWidget(panel_der)
        splitter.setSizes([350, 950])
        self._crear_atajos_teclado()

    def _crear_atajos_teclado(self):
        QShortcut(QKeySequence("Ctrl+X"), self).activated.connect(self.cortar_nota_seleccionada)
        QShortcut(QKeySequence("Ctrl+C"), self).activated.connect(self.copiar_nota_seleccionada)
        QShortcut(QKeySequence("Ctrl+V"), self).activated.connect(self.pegar_nota_en_seleccionada)

    def configuracion_inicial(self):
        self.carpeta_notas = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta de notas", os.path.expanduser("~"))
        if not self.carpeta_notas: sys.exit()
        config_path = get_config_path(self.carpeta_notas)
        if config_path.exists():
            dialogo = DialogoInicioSesion(self)
            accion = dialogo.exec()
            if accion == 1: self.iniciar_con_password_existente()
            elif accion == 2: self.cambiar_password_maestra()
            else: sys.exit()
        else:
            self.crear_nueva_password()

    def crear_nueva_password(self):
        password, ok = QInputDialog.getText(self, "Nueva Contraseña Maestra", "Introduce tu contraseña (mínimo 8 caracteres):", QLineEdit.EchoMode.Password)
        if not ok or len(password) < 8:
            QMessageBox.critical(self, "Error", "Contraseña inválida."); sys.exit()
        self.password_maestra = password
        save_password_hash(self.carpeta_notas, password)
        self.construir_arbol()

    def iniciar_con_password_existente(self):
        while True:
            password, ok = QInputDialog.getText(self, "Iniciar Sesión", "Introduce tu contraseña maestra:", QLineEdit.EchoMode.Password)
            if not ok: sys.exit()
            if verify_password(self.carpeta_notas, password):
                self.password_maestra = password
                self.construir_arbol()
                break
            else:
                resp = QMessageBox.critical(self, "Error", "Contraseña incorrecta.\n¿Intentarlo de nuevo?", QMessageBox.StandardButton.Retry | QMessageBox.StandardButton.Cancel)
                if resp != QMessageBox.StandardButton.Retry: sys.exit()

    def cambiar_password_maestra(self):
        pass_antigua, ok = QInputDialog.getText(self, "Verificación", "Introduce tu contraseña ACTUAL:", QLineEdit.EchoMode.Password)
        if not ok or not verify_password(self.carpeta_notas, pass_antigua):
            QMessageBox.critical(self, "Error", "Contraseña antigua incorrecta."); sys.exit()
        pass_nueva, ok = QInputDialog.getText(self, "Nueva Contraseña", "Introduce tu NUEVA contraseña (mínimo 8 caracteres):", QLineEdit.EchoMode.Password)
        if not ok or len(pass_nueva) < 8:
            QMessageBox.critical(self, "Error", "Nueva contraseña inválida."); sys.exit()
        
        dialogo = DialogoProgreso("Cambiando contraseña...", "Recifrando notas...", self)
        dialogo.show(); QApplication.processEvents()
        try:
            self.recifrar_notas(pass_antigua, pass_nueva)
            save_password_hash(self.carpeta_notas, pass_nueva)
            self.password_maestra = pass_nueva
            self.construir_arbol()
            QMessageBox.information(self, "Éxito", "Contraseña actualizada y notas recifradas.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error al recifrar:\n{e}")
        finally:
            dialogo.close()

    def recifrar_notas(self, pass_antigua, pass_nueva):
        for archivo in Path(self.carpeta_notas).rglob("*.txt"):
            if es_archivo_cifrado(str(archivo)):
                contenido = descifrar_archivo(str(archivo), pass_antigua)
                cifrar_archivo(str(archivo), contenido, pass_nueva)

    def construir_arbol(self):
        self.arbol.clear()
        ruta_raiz = Path(self.carpeta_notas)
        if not ruta_raiz.exists(): return
        item_raiz = QTreeWidgetItem(self.arbol)
        item_raiz.setText(0, f"📁 {ruta_raiz.name}")
        item_raiz.setForeground(0, self.color_texto_carpeta)
        item_raiz.setFont(0, QFont("Segoe UI", 11, QFont.Weight.Bold))
        item_raiz.setData(0, Qt.ItemDataRole.UserRole, {"tipo": "carpeta", "ruta": str(ruta_raiz)})
        self._construir_subarbol(ruta_raiz, item_raiz)
        self.arbol.expandAll()
        self.arbol.header().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.barra_estado.setText(f" Total: {len(list(ruta_raiz.rglob('*.txt')))} notas")

    def _construir_subarbol(self, ruta_padre: Path, item_padre: QTreeWidgetItem):
        try:
            for entrada in sorted(ruta_padre.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
                if entrada.is_dir():
                    item = QTreeWidgetItem(item_padre)
                    item.setText(0, f" {entrada.name}")
                    item.setForeground(0, self.color_texto_carpeta)
                    item.setFont(0, QFont("Segoe UI", 11, QFont.Weight.Bold))
                    item.setData(0, Qt.ItemDataRole.UserRole, {"tipo": "carpeta", "ruta": str(entrada)})
                    self._construir_subarbol(entrada, item)
                elif entrada.suffix.lower() == '.txt':
                    item = QTreeWidgetItem(item_padre)
                    if es_archivo_cifrado(str(entrada)):
                        item.setText(0, f"🔒 {entrada.name}")
                        item.setForeground(0, self.color_texto_cifrado)
                        item.setBackground(0, QColor(COLORS['cifrado']))
                    else:
                        item.setText(0, f" {entrada.name}")
                        item.setForeground(0, self.color_texto_normal)
                        item.setBackground(0, QColor(COLORS['sin_cifrar']))
                    item.setData(0, Qt.ItemDataRole.UserRole, {"tipo": "nota", "ruta": str(entrada)})
        except PermissionError: pass

    def cargar_nota(self, item, columna):
        datos = item.data(0, Qt.ItemDataRole.UserRole)
        if not datos or datos.get("tipo") != "nota": return
        if self.modificado:
            if QMessageBox.question(self, "Guardar", "¿Guardar cambios?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                self.guardar_nota()
        ruta = Path(datos["ruta"])
        if not ruta.exists():
            QMessageBox.critical(self, "Error", "Archivo eliminado o movido."); self.construir_arbol(); return
        self.archivo_actual = str(ruta)
        try:
            contenido = descifrar_archivo(self.archivo_actual, self.password_maestra) if es_archivo_cifrado(self.archivo_actual) else open(self.archivo_actual, 'r', encoding='utf-8').read()
            self.editor.setPlainText(contenido)
            self.modificado = False
            self.barra_estado.setText(f"📄 {ruta.name}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo leer la nota:\n{e}")

    def nueva_nota(self):
        self.archivo_actual = None; self.editor.clear(); self.editor.setFocus(); self.modificado = False

    def guardar_nota(self):
        if not self.archivo_actual:
            nombre, ok = QInputDialog.getText(self, "Nombre", "Nombre del archivo (ej: nota.txt):")
            if not ok: return
            if not nombre.endswith(".txt"): nombre += ".txt"
            self.archivo_actual = str(Path(self.carpeta_notas) / nombre)
        try:
            Path(self.archivo_actual).parent.mkdir(parents=True, exist_ok=True)
            open(self.archivo_actual, 'w', encoding='utf-8').write(self.editor.toPlainText())
            self.modificado = False; self.construir_arbol()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def cifrar_nota_actual(self):
        if not self.archivo_actual or not os.path.exists(self.archivo_actual):
            QMessageBox.warning(self, "Aviso", "Guarda la nota primero."); return
        if es_archivo_cifrado(self.archivo_actual):
            QMessageBox.information(self, "Info", "Ya está cifrada."); return
        try:
            cifrar_archivo(self.archivo_actual, self.editor.toPlainText(), self.password_maestra)
            self.construir_arbol(); QMessageBox.information(self, "Éxito", "Cifrada.")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def descifrar_nota_actual(self):
        if not self.archivo_actual or not os.path.exists(self.archivo_actual): return
        if not es_archivo_cifrado(self.archivo_actual): return
        try:
            contenido = descifrar_archivo(self.archivo_actual, self.password_maestra)
            open(self.archivo_actual, 'w', encoding='utf-8').write(contenido)
            self.editor.setPlainText(contenido); self.construir_arbol()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def importar_desde_otra_carpeta(self):
        origen = QFileDialog.getExistingDirectory(self, "Carpeta ORIGEN")
        if not origen: return
        if QMessageBox.question(self, "Importar", f"¿Importar desde:\n{origen}?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        dialogo = DialogoProgreso("Importando...", "Copiando...", self); dialogo.show(); QApplication.processEvents()
        res = importar_notas(origen, self.carpeta_notas); dialogo.close()
        QMessageBox.information(self, "Resultado", f"✅ {res['exitosos']} | ⏭️ {res['omitos']} | ❌ {res['fallidos']}")
        self.construir_arbol()

    def cambiar_tamano_fuente(self, t): self.editor.setFontPointSize(t)
    def marcar_modificado(self): self.modificado = True; self.barra_estado.setText("⚠️ Cambios sin guardar")

    def salir_programa(self):
        if self.modificado:
            resp = QMessageBox.question(self, "Salir", "¿Guardar cambios?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
            if resp == QMessageBox.StandardButton.Yes: self.guardar_nota()
            elif resp == QMessageBox.StandardButton.Cancel: return
        self.close()

    def closeEvent(self, event):
        if self.modificado:
            resp = QMessageBox.question(self, "Salir", "¿Guardar cambios?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
            if resp == QMessageBox.StandardButton.Yes: self.guardar_nota(); event.accept()
            elif resp == QMessageBox.StandardButton.No: event.accept()
            else: event.ignore()
        else: event.accept()

    def _obtener_item_seleccionado(self):
        items = self.arbol.selectedItems()
        return items[0] if items else None

    def cortar_nota_seleccionada(self):
        item = self._obtener_item_seleccionado()
        if not item: return
        datos = item.data(0, Qt.ItemDataRole.UserRole)
        if not datos or datos.get("tipo") != "nota": return
        self.nota_en_portapapeles = datos["ruta"]; self.modo_portapapeles = "cortar"
        item.setForeground(0, self.color_cortado); item.setFont(0, QFont("Segoe UI", 11, QFont.Weight.Bold))

    def copiar_nota_seleccionada(self):
        item = self._obtener_item_seleccionado()
        if not item: return
        datos = item.data(0, Qt.ItemDataRole.UserRole)
        if not datos or datos.get("tipo") != "nota": return
        self.nota_en_portapapeles = datos["ruta"]; self.modo_portapapeles = "copiar"
        item.setForeground(0, self.color_copiado); item.setFont(0, QFont("Segoe UI", 11, QFont.Weight.Bold))

    def pegar_nota_en_seleccionada(self):
        if not self.nota_en_portapapeles: return
        item = self._obtener_item_seleccionado()
        if not item: return
        datos = item.data(0, Qt.ItemDataRole.UserRole)
        if not datos or datos.get("tipo") != "carpeta": return
        self._ejecutar_pegado(Path(datos["ruta"]))

    def _ejecutar_pegado(self, ruta_destino_carpeta):
        ruta_origen = Path(self.nota_en_portapapeles)
        ruta_destino = ruta_destino_carpeta / ruta_origen.name
        if ruta_origen.resolve() == ruta_destino.resolve(): return
        if ruta_destino.exists():
            if QMessageBox.question(self, "Existente", "¿Sobrescribir?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes: return
        try:
            if self.modo_portapapeles == "cortar":
                shutil.move(str(ruta_origen), str(ruta_destino))
                if self.archivo_actual and Path(self.archivo_actual).resolve() == ruta_origen.resolve(): self.archivo_actual = str(ruta_destino)
            else: shutil.copy2(str(ruta_origen), str(ruta_destino))
            self.nota_en_portapapeles = None; self.modo_portapapeles = None; self.construir_arbol()
        except Exception as e: QMessageBox.critical(self, "Error", str(e))

    def menu_contextual_arbol(self, pos):
        item = self.arbol.itemAt(pos)
        if not item: return
        datos = item.data(0, Qt.ItemDataRole.UserRole)
        if not datos: return
        menu = QMenu(self)
        if datos.get("tipo") == "carpeta":
            menu.addAction("📁 Nueva carpeta", lambda: self._crear_carpeta(datos["ruta"]))
            menu.addAction("✏️ Renombrar", lambda: self._renombrar_carpeta(datos["ruta"]))
            menu.addAction("🗑️ Eliminar", lambda: self._eliminar_carpeta(datos["ruta"]))
            if self.nota_en_portapapeles:
                menu.addSeparator()
                menu.addAction("📌 Pegar aquí", lambda: self._ejecutar_pegado(Path(datos["ruta"])))
        elif datos.get("tipo") == "nota":
            menu.addAction("✂️ Cortar", lambda: self.cortar_nota_ruta(datos["ruta"]))
            menu.addAction(" Copiar", lambda: self.copiar_nota_ruta(datos["ruta"]))
            menu.addAction("📦 Mover a...", lambda: self._mover_nota(datos["ruta"]))
            menu.addSeparator()
            menu.addAction("🗑️ Eliminar", lambda: self._eliminar_nota(datos["ruta"]))
            menu.addAction("✏️ Renombrar", lambda: self._renombrar_nota(datos["ruta"]))
        menu.exec(self.arbol.viewport().mapToGlobal(pos))

    def cortar_nota_ruta(self, ruta): self.nota_en_portapapeles = ruta; self.modo_portapapeles = "cortar"
    def copiar_nota_ruta(self, ruta): self.nota_en_portapapeles = ruta; self.modo_portapapeles = "copiar"
    
    def _crear_carpeta(self, ruta):
        nombre, ok = QInputDialog.getText(self, "Nueva carpeta", "Nombre:")
        if ok and nombre:
            try: (Path(ruta) / nombre).mkdir(parents=True, exist_ok=True); self.construir_arbol()
            except Exception as e: QMessageBox.critical(self, "Error", str(e))

    def _renombrar_carpeta(self, ruta):
        actual = Path(ruta).name
        nuevo, ok = QInputDialog.getText(self, "Renombrar", "Nuevo nombre:", text=actual)
        if ok and nuevo and nuevo != actual:
            try: Path(ruta).rename(Path(ruta).parent / nuevo); self.construir_arbol()
            except Exception as e: QMessageBox.critical(self, "Error", str(e))

    def _eliminar_carpeta(self, ruta):
        if QMessageBox.warning(self, "Eliminar", f"¿Eliminar carpeta y TODO su contenido?\n{ruta}", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try: shutil.rmtree(ruta); self.construir_arbol()
            except Exception as e: QMessageBox.critical(self, "Error", str(e))

    def _eliminar_nota(self, ruta):
        if QMessageBox.question(self, "Eliminar", f"¿Eliminar nota?\n{ruta}", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                os.remove(ruta)
                if self.archivo_actual == ruta: self.editor.clear(); self.archivo_actual = None
                self.construir_arbol()
            except Exception as e: QMessageBox.critical(self, "Error", str(e))

    def _renombrar_nota(self, ruta):
        actual = Path(ruta).name
        nuevo, ok = QInputDialog.getText(self, "Renombrar", "Nuevo nombre:", text=actual)
        if ok and nuevo and nuevo != actual:
            if not nuevo.endswith(".txt"): nuevo += ".txt"
            try:
                Path(ruta).rename(Path(ruta).parent / nuevo)
                if self.archivo_actual == ruta: self.archivo_actual = str(Path(ruta).parent / nuevo)
                self.construir_arbol()
            except Exception as e: QMessageBox.critical(self, "Error", str(e))

    def _mover_nota(self, ruta_nota):
        destino = QFileDialog.getExistingDirectory(self, "Carpeta destino", self.carpeta_notas)
        if not destino: return
        self.nota_en_portapapeles = ruta_nota; self.modo_portapapeles = "cortar"
        self._ejecutar_pegado(Path(destino))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    ventana = NotaRapidaPC()
    ventana.show()
    sys.exit(app.exec())