# Sistema de Chamados
# Para outra seção e computador, alterar os caminhos e variáveis: ASSISTENTES, SERVER_HOST, COLABORADORES, POSTOS

# Requisitos:
# - Pasta de rede para armazenar o banco de dados SQLite
# - Computador e TV na mesma rede ethernet

import sys
import sqlite3
from datetime import datetime
import socket
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QLabel, QLineEdit, QPushButton, QHBoxLayout, QScrollArea, QMessageBox, QComboBox, QDialog)
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QIcon, QPixmap
import pandas as pd
import os

# Configurações
DB_PATH = "Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\1 - PROJETO CHAMADO\\database_geral.db"
SERVER_HOST = "10.1.36.170" # IPV4 da TV
SERVER_PORT = 5000
EXCEL_PATH = "Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\1 - PROJETO CHAMADO\\dados_geral.xlsx"
IMAGE_DIR = "Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\1 - PROJETO CHAMADO\\static\\postos.png"
ASSISTENTES = {
    1: "Anderson", 2: "Artur", 3: "Edegar", 4: "Evanir",
    5: "Gabriel", 6: "Laércio", 7: "Gustavo", 8: "Vinicius J", 
    9: "Sidnei"
}

# Função para obter o caminho correto no executável ou no script
def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS chamados 
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  nome_colaborador TEXT,
                  motivo TEXT,
                  local TEXT,
                  assistente_id INTEGER,
                  status TEXT DEFAULT 'Aberto',
                  data_abertura TEXT,
                  data_assumido TEXT,
                  data_chegada TEXT,
                  data_encerramento TEXT,
                  assistente TEXT,
                  tipo TEXT,
                  reuniao_clicado TEXT DEFAULT 'NÃO',
                  fora_sala_clicado TEXT DEFAULT 'NÃO')''')
    c.execute('''PRAGMA table_info(chamados)''')
    columns = [col[1] for col in c.fetchall()]
    if 'tipo' not in columns:
        c.execute('''ALTER TABLE chamados ADD COLUMN tipo TEXT''')
    if 'data_assumido' not in columns:
        c.execute('''ALTER TABLE chamados ADD COLUMN data_assumido TEXT''')
    if 'data_chegada' not in columns:
        c.execute('''ALTER TABLE chamados ADD COLUMN data_chegada TEXT''')
    if 'reuniao_clicado' not in columns:
        c.execute('''ALTER TABLE chamados ADD COLUMN reuniao_clicado TEXT DEFAULT 'NÃO' ''')
    if 'fora_sala_clicado' not in columns:
        c.execute('''ALTER TABLE chamados ADD COLUMN fora_sala_clicado TEXT DEFAULT 'NÃO' ''')
    conn.commit()
    conn.close()

class ImageDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Informações de Postos")
        self.setGeometry(200, 200, 800, 600)

        layout = QVBoxLayout()
        self.setLayout(layout)

        image_label = QLabel()
        pixmap = QPixmap(IMAGE_DIR)
        if pixmap.isNull():
            image_label.setText("Erro ao carregar a imagem.")
        else:
            image_label.setPixmap(pixmap.scaled(780, 500, Qt.AspectRatioMode.KeepAspectRatio))
        image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(image_label)

        close_btn = QPushButton("Fechar")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                padding: 8px;
                border-radius: 6px;
                font-weight: 500;
                font-size: 16px;
                border: none;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
            }
        """)
        close_btn.clicked.connect(self.close)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignCenter)

class ColaboradorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Chamados - Colaborador")
        self.setWindowIcon(QIcon(resource_path("telefone.ico")))

        widget = QWidget()
        self.setCentralWidget(widget)
        main_layout = QVBoxLayout()
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)
        widget.setLayout(main_layout)

        widget.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f0f2f5, stop:1 #e4e7eb);
                font-family: 'Segoe UI', sans-serif;
                font-size: 16px;
                color: #333;
            }
            QLabel { font-weight: 500; }
        """)

        header = QWidget()
        header_layout = QHBoxLayout()
        header.setLayout(header_layout)
        header.setStyleSheet("background-color: #2563eb; padding: 10px; border-radius: 8px;")
        header_label = QLabel("Sistema de Chamados - Colaborador")
        header_label.setStyleSheet("color: white; font-size: 20px; font-weight: bold;")
        header_layout.addWidget(header_label)
        main_layout.addWidget(header)

        init_db()

        form_widget = QWidget()
        form_layout = QVBoxLayout()
        form_layout.setSpacing(5)
        form_widget.setLayout(form_layout)
        form_widget.setStyleSheet("""
            QWidget {
                background-color: #ffffff;
                padding: 10px;
                border-radius: 8px;
                border: 2px solid #d1d5db;
            }
        """)

        nome_layout = QHBoxLayout()
        nome_label = QLabel("Seu Nome:")
        nome_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #1f2937; min-width: 120px;")
        nome_layout.addWidget(nome_label)
        self.nome_combo = QComboBox()
        self.nome_combo.addItems([
            "Escolha o nome do colaborador",
            "JEREMIAS ERNANI SKLARSKY",
            "ANDERSON RODRIGO BARBIERI",
            "EDEGAR TRINDADE DOS SANTOS",
            "DANIEL TEODORO DOS SANTOS",
            "RUBENS NEUMANN",
            "GABRIEL ANTONIO DE VARGAS IRRACABAL",
            "VINICIUS BATISTA DE FRANCA",
            "ARTUR EGIDIO DAL RI",
            "GUSTAVO HENRIQUE LISOT",
            "ANTONIO CARLOS KRUHS",
            "EVANIR SCHRAMMEL",
            "ARCISO MARTINI",
            "SIDNEI ROSA",
            "MAICON LUIZ ZARPELON",
            "GILBERTO TRINDADE DOS SANTOS",
            "JACO DE JESUS SANTANA",
            "NELSON BRIZOLA",
            "NICOLAS BOLDUAN",
            "DANIEL FRANCISCO SILVA",
            "VALDENEIS DA COSTA",
            "MIGUEL VASCONCELOS DE OLIVEIRA",
            "GABRIEL OLIVEIRA BECKER",
            "GABRIEL ROVER BARBIERI",
            "WILLIAM PETRY",
            "GUSTAVO RIBEIRO DA SILVA",
            "LUIS CARLOS SOUZA",
            "CLEITON LUIS SIMIONI",
            "ANDERSON CARLOS STOPEIRA",
            "JEAN CARLOS WISCHRAL",
            "LEANDRO LUIZ DA SILVA",
            "VINICIUS JAMES JENSEN"
        ])
        self.nome_combo.setCurrentIndex(0)
        self.nome_combo.setStyleSheet("""
            QComboBox {
                padding: 8px;
                border: 2px solid #9ca3af;
                border-radius: 6px;
                font-size: 15px;
                background-color: #f9fafb;
            }
            QComboBox:focus { border-color: #2563eb; background-color: #ffffff; }
        """)
        nome_layout.addWidget(self.nome_combo, stretch=1)
        form_layout.addLayout(nome_layout)

        motivo_layout = QHBoxLayout()
        motivo_label = QLabel("Motivo:")
        motivo_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #1f2937; min-width: 120px;")
        motivo_layout.addWidget(motivo_label)
        self.motivo_input = QLineEdit()
        self.motivo_input.setPlaceholderText("Descreva o motivo do chamado")
        self.motivo_input.setStyleSheet("""
            QLineEdit {
                padding: 8px;
                border: 2px solid #9ca3af;
                border-radius: 6px;
                font-size: 15px;
                background-color: #f9fafb;
            }
            QLineEdit:focus { border-color: #2563eb; background-color: #ffffff; }
        """)
        motivo_layout.addWidget(self.motivo_input, stretch=1)
        form_layout.addLayout(motivo_layout)

        obs_label = QLabel("Obs: Para chamados para a qualidade (Laércio), selecione o tipo de chamado ASSISTÊNCIA e informe a OBRA e o TESTE que o técnico deverá executar.")
        obs_label.setStyleSheet("color: #dc2626; font-size: 14px; font-style: italic;")
        form_layout.addWidget(obs_label)

        local_layout = QHBoxLayout()
        local_label = QLabel("Local:")
        local_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #1f2937; min-width: 120px;")
        local_layout.addWidget(local_label)
        self.local_combo = QComboBox()
        self.local_combo.addItems([
            "Escolha o local do chamado",
            "MONTAGEM FRANCIS",
            "MONTAGEM KAPLAN E PELTON",
            "MONTAGEM VÁLVULAS",
            "SERVIÇOS",
            "TUBULAÇÕES",
            "ROTORES",
            "EXPEDIÇÃO",
            "CABINE DE TESTE",
            "AJUSTE MECÂNICO"
        ])
        self.local_combo.setCurrentIndex(0)
        self.local_combo.setStyleSheet("""
            QComboBox {
                padding: 8px;
                border: 2px solid #9ca3af;
                border-radius: 6px;
                font-size: 15px;
                background-color: #f9fafb;
            }
            QComboBox:focus { border-color: #2563eb; background-color: #ffffff; }
        """)
        local_layout.addWidget(self.local_combo, stretch=1)

        info_btn = QPushButton()
        info_btn.setIcon(QIcon.fromTheme("dialog-information"))
        info_btn.setStyleSheet("""
            QPushButton {
                padding: 5px;
                border: none;
                background: none;
            }
            QPushButton:hover {
                background-color: #e5e7eb;
                border-radius: 4px;
            }
        """)
        info_btn.setFixedSize(24, 24)
        info_btn.clicked.connect(self.show_image_dialog)
        local_layout.addWidget(info_btn)
        form_layout.addLayout(local_layout)

        tipo_layout = QHBoxLayout()
        tipo_label = QLabel("Tipo de Chamado:")
        tipo_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #1f2937; min-width: 120px;")
        tipo_layout.addWidget(tipo_label)
        self.tipo_combo = QComboBox()
        self.tipo_combo.addItems(["Notificação", "Assistência"])
        self.tipo_combo.setStyleSheet("""
            QComboBox {
                padding: 8px;
                border: 2px solid #9ca3af;
                border-radius: 6px;
                font-size: 15px;
                background-color: #f9fafb;
            }
            QComboBox:focus { border-color: #2563eb; background-color: #ffffff; }
        """)
        tipo_layout.addWidget(self.tipo_combo, stretch=1)
        form_layout.addLayout(tipo_layout)

        assistente_layout = QHBoxLayout()
        assistente_label = QLabel("ID do Assistente (1-9):")
        assistente_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #1f2937; min-width: 120px;")
        assistente_layout.addWidget(assistente_label)
        self.assistente_input = QLineEdit()
        self.assistente_input.setPlaceholderText("Digite o ID do assistente")
        self.assistente_input.setStyleSheet("""
            QLineEdit {
                padding: 8px;
                border: 2px solid #9ca3af;
                border-radius: 6px;
                font-size: 15px;
                background-color: #f9fafb;
            }
            QLineEdit:focus { border-color: #2563eb; background-color: #ffffff; }
        """)
        assistente_layout.addWidget(self.assistente_input, stretch=1)
        form_layout.addLayout(assistente_layout)

        assistentes_label = QLabel("1-Anderson, 2-Artur, 3-Edegar, 4-Evanir, 5-Gabriel, 6-Laércio, 7-Gustavo, 8-Vinicius J, 9-Sidnei", alignment=Qt.AlignmentFlag.AlignCenter)
        assistentes_label.setStyleSheet("color: #6b7280; font-size: 14px; margin-top: 3px; margin-bottom: 5px;")
        form_layout.addWidget(assistentes_label)

        self.abrir_btn = QPushButton("Abrir Chamado")
        self.abrir_btn.setIcon(QIcon.fromTheme("document-new"))
        self.abrir_btn.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                padding: 10px;
                border-radius: 6px;
                font-weight: 500;
                font-size: 16px;
                border: none;
            }
            QPushButton:hover {
                background-color: #1d4ed8;
            }
        """)
        self.abrir_btn.clicked.connect(self.abrir_chamado)
        form_layout.addWidget(self.abrir_btn)

        main_layout.addWidget(form_widget)

        main_layout.addWidget(QLabel("Seus Chamados:", styleSheet="font-size: 18px; font-weight: bold; margin-top: 15px; margin-bottom: 5px;"))
        self.chamados_widget = QWidget()
        self.chamados_layout = QVBoxLayout()
        self.chamados_widget.setLayout(self.chamados_layout)
        scroll = QScrollArea()
        scroll.setWidget(self.chamados_widget)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea {
                background-color: #ffffff;
                border: 2px solid #d1d5db;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        main_layout.addWidget(scroll)

        main_layout.setStretch(1, 2)
        main_layout.setStretch(3, 5)

        footer_label = QLabel("Sistema de Chamados v2.0 | Desenvolvido por viniciusj", alignment=Qt.AlignmentFlag.AlignCenter)
        footer_label.setStyleSheet("font-size: 14px; color: #6b7280; margin-top: 10px;")
        main_layout.addWidget(footer_label)

        self.timers = {}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.atualizar_chamados)
        self.timer.start(2000)
        self.atualizar_chamados()

        self.showMaximized()

    def show_image_dialog(self):
        dialog = ImageDialog(self)
        dialog.exec()

    def abrir_chamado(self):
        nome = self.nome_combo.currentText()
        motivo = self.motivo_input.text()
        local = self.local_combo.currentText()
        tipo = self.tipo_combo.currentText()
        try:
            assistente_id = int(self.assistente_input.text())
            if assistente_id not in ASSISTENTES:
                raise ValueError
        except ValueError:
            QMessageBox.warning(self, "Erro", "ID do assistente deve ser entre 1 e 9!")
            return

        if not all([nome, motivo, local]) or nome == "Escolha o nome do colaborador" or local == "Escolha o local do chamado":
            QMessageBox.warning(self, "Erro", "Preencha todos os campos corretamente!")
            return

        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            data_abertura = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            c.execute('''INSERT INTO chamados (nome_colaborador, motivo, local, assistente_id, tipo, data_abertura, reuniao_clicado, fora_sala_clicado)
                         VALUES (?, ?, ?, ?, ?, ?, 'NÃO', 'NÃO')''', 
                         (nome, motivo, local, assistente_id, tipo, data_abertura))
            conn.commit()
            chamado_id = c.lastrowid
            conn.close()

            conn = sqlite3.connect(DB_PATH)
            df = pd.read_sql_query("SELECT id, nome_colaborador, motivo, local, data_abertura, data_assumido, data_chegada, data_encerramento, assistente, tipo, status, reuniao_clicado, fora_sala_clicado FROM chamados", conn)
            df.to_excel(EXCEL_PATH, index=False)
            conn.close()
            print(f"Chamado {chamado_id} adicionado ao Excel em {EXCEL_PATH}")

            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect((SERVER_HOST, SERVER_PORT))
                s.sendall(b"Novo chamado aberto")
        except Exception as e:
            QMessageBox.warning(self, "Erro", f"Falha ao abrir chamado: {e}")
            return

        self.nome_combo.setCurrentIndex(0)
        self.motivo_input.clear()
        self.local_combo.setCurrentIndex(0)
        self.tipo_combo.setCurrentIndex(0)
        self.assistente_input.clear()

        self.atualizar_chamados()
        msg = QMessageBox()
        msg.setWindowTitle("Sucesso")
        msg.setText("Chamado aberto com sucesso!")
        msg.setIconPixmap(QIcon(resource_path("check_verde.ico")).pixmap(32, 32))
        msg.exec()

    def atualizar_chamados(self):
        try:
            for chamado_id in list(self.timers.keys()):
                self.timers[chamado_id].stop()
                del self.timers[chamado_id]

            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("SELECT id, motivo, local, status, assistente_id, tipo, data_assumido, data_chegada FROM chamados WHERE status NOT IN ('Encerrado', 'Lido')")
            chamados = c.fetchall()
            conn.close()

            for i in reversed(range(self.chamados_layout.count())):
                self.chamados_layout.itemAt(i).widget().setParent(None)

            for chamado in chamados:
                id, motivo, local, status, assistente_id, tipo, data_assumido, data_chegada = chamado
                assistente_nome = ASSISTENTES.get(assistente_id, "Desconhecido")
                if status == "Aberto":
                    status_text = status
                elif status == "Em atendimento":
                    status_text = f"{assistente_nome} está indo atender"
                elif status == "Reunião":
                    status_text = f"{assistente_nome} está em reunião! Aguarde...."
                elif status == "Fora da sala":
                    status_text = f"{assistente_nome} está fora da sala! Aguarde...."

                chamado_widget = QWidget()
                chamado_layout = QHBoxLayout()
                chamado_layout.setSpacing(10)
                chamado_widget.setLayout(chamado_layout)
                chamado_widget.setStyleSheet("""
                    QWidget {
                        background-color: %s;
                        border: 2px solid #e5e7eb;
                        border-radius: 8px;
                        padding: 12px;
                        margin-bottom: 8px;
                    }
                    QWidget:hover { background-color: #f3f4f6; }
                """ % ("#fefcbf" if status == "Aberto" else "#bfdbfe" if status == "Em atendimento" else "#f87171"))

                icon_label = QLabel()
                icon_label.setPixmap(QIcon.fromTheme("dialog-information" if tipo == "Notificação" else "system-help").pixmap(24, 24))
                chamado_layout.addWidget(icon_label)

                texto = f"ID: {id} | Motivo: {motivo} | Local: {local} | Tipo: {tipo} | Status: <b>{status_text}</b>"
                
                if tipo == "Assistência" and status == "Em atendimento" and data_assumido:
                    timer_label = QLabel("00:00:00")
                    timer_label.setStyleSheet("font-size: 16px; color: #1f2937; font-weight: bold;")
                    texto += " | Tempo: "
                    chamado_label = QLabel(texto)
                    chamado_label.setStyleSheet("font-size: 16px; color: #1f2937;")
                    chamado_label.setTextFormat(Qt.TextFormat.RichText)
                    chamado_layout.addWidget(chamado_label, stretch=1)
                    chamado_layout.addWidget(timer_label)

                    if id not in self.timers:
                        self.timers[id] = QTimer(self)
                        start_time = datetime.strptime(data_assumido, '%Y-%m-%d %H:%M:%S')
                        def update_timer():
                            try:
                                elapsed = (datetime.now() - start_time).total_seconds()
                                hours = int(elapsed // 3600)
                                minutes = int((elapsed % 3600) // 60)
                                seconds = int(elapsed % 60)
                                timer_label.setText(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
                            except RuntimeError:
                                if id in self.timers:
                                    self.timers[id].stop()
                                    del self.timers[id]
                        self.timers[id].timeout.connect(update_timer)
                        self.timers[id].start(1000)
                        update_timer()
                else:
                    chamado_label = QLabel(texto)
                    chamado_label.setStyleSheet("font-size: 16px; color: #1f2937;")
                    chamado_label.setTextFormat(Qt.TextFormat.RichText)
                    chamado_layout.addWidget(chamado_label, stretch=1)

                if tipo == "Assistência" and status == "Em atendimento":
                    chegada_btn = QPushButton("Chegada do Técnico")
                    chegada_btn.setIcon(QIcon.fromTheme("dialog-ok"))
                    chegada_btn.setStyleSheet("""
                        QPushButton {
                            background-color: #d97706;
                            color: white;
                            padding: 10px 20px;
                            border-radius: 6px;
                            font-weight: 500;
                            font-size: 16px;
                            border: none;
                            margin-left: 10px;
                        }
                        QPushButton:hover {
                            background-color: #b45309;
                        }
                        QPushButton:disabled {
                            background-color: #9ca3af;
                            color: #e5e7eb;
                        }
                    """)
                    chegada_btn.clicked.connect(lambda checked, id=id: self.registrar_chegada(id))
                    chegada_btn.setEnabled(not data_chegada)
                    chamado_layout.addWidget(chegada_btn)

                    encerrar_btn = QPushButton("Encerrar")
                    encerrar_btn.setIcon(QIcon.fromTheme("dialog-ok"))
                    encerrar_btn.setStyleSheet("""
                        QPushButton {
                            background-color: #16a34a;
                            color: white;
                            padding: 10px 20px;
                            border-radius: 6px;
                            font-weight: 500;
                            font-size: 16px;
                            border: none;
                            margin-left: 10px;
                        }
                        QPushButton:hover {
                            background-color: #15803d;
                        }
                    """)
                    encerrar_btn.clicked.connect(lambda checked, id=id: self.encerrar_chamado(id))
                    chamado_layout.addWidget(encerrar_btn)

                self.chamados_layout.addWidget(chamado_widget)
        except Exception as e:
            print(f"Erro ao atualizar chamados: {e}")

    def registrar_chegada(self, id):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            data_chegada = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            c.execute("UPDATE chamados SET data_chegada = ? WHERE id = ?", (data_chegada, id))
            conn.commit()
            conn.close()

            if id in self.timers:
                self.timers[id].stop()
                del self.timers[id]

            conn = sqlite3.connect(DB_PATH)
            df = pd.read_sql_query("SELECT id, nome_colaborador, motivo, local, data_abertura, data_assumido, data_chegada, data_encerramento, assistente, tipo, status, reuniao_clicado, fora_sala_clicado FROM chamados", conn)
            df.to_excel(EXCEL_PATH, index=False)
            conn.close()
            print(f"Chegada do técnico registrada para chamado {id} e Excel atualizado")

            self.atualizar_chamados()
        except Exception as e:
            QMessageBox.warning(self, "Erro", f"Falha ao registrar chegada: {e}")

    def encerrar_chamado(self, id):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("SELECT assistente_id FROM chamados WHERE id = ?", (id,))
            assistente_id = c.fetchone()[0]
            assistente_nome = ASSISTENTES.get(assistente_id, "Desconhecido")
            data_encerramento = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            c.execute("UPDATE chamados SET status = 'Encerrado', data_encerramento = ?, assistente = ? WHERE id = ?", 
                      (data_encerramento, assistente_nome, id))
            conn.commit()
            conn.close()

            if id in self.timers:
                self.timers[id].stop()
                del self.timers[id]

            conn = sqlite3.connect(DB_PATH)
            df = pd.read_sql_query("SELECT id, nome_colaborador, motivo, local, data_abertura, data_assumido, data_chegada, data_encerramento, assistente, tipo, status, reuniao_clicado, fora_sala_clicado FROM chamados", conn)
            df.to_excel(EXCEL_PATH, index=False)
            conn.close()
            print(f"Chamado {id} encerrado e Excel atualizado")

            self.atualizar_chamados()
        except Exception as e:
            QMessageBox.warning(self, "Erro", f"Falha ao encerrar chamado: {e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ColaboradorWindow()
    window.show()
    sys.exit(app.exec())