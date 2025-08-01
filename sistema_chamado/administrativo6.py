# Sistema de Chamados
# Para outra seção e computador, alterar os caminhos e variáveis: ASSISTENTES, SERVER_HOST, COLABORADORES, POSTOS

# Requisitos:
# - Pasta de rede para armazenar o banco de dados SQLite
# - Computador e TV na mesma rede ethernet

import sys
import sqlite3
from datetime import datetime
import socket
import threading
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QLabel, QPushButton, QHBoxLayout, QScrollArea)
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QIcon
import pandas as pd
import os

# Configurações
DB_PATH = "Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\1 - PROJETO CHAMADO\\database_geral.db"
HOST = "10.1.36.170" # IPV4 da TV
PORT = 5000
EXCEL_PATH = "Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\1 - PROJETO CHAMADO\\dados_geral.xlsx"
ASSISTENTES = {
    1: "Anderson", 2: "Artur", 3: "Edegar", 4: "Evanir",
    5: "Gabriel", 6: "Laércio", 7: "Gustavo", 8: "Vinicius J", 
    9: "Sidnei"
}
BEEP_PATH = "Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\1 - PROJETO CHAMADO\\static\\beep.mp3"
PLIN_PATH = "Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\1 - PROJETO CHAMADO\\static\\plin.mp3"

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

class AdministrativoWindow(QMainWindow):
    def __init__(self):
        super(AdministrativoWindow, self).__init__()
        self.setWindowTitle("Chamados - Administrativo")
        self.setWindowIcon(QIcon(resource_path("telefone.ico")))

        widget = QWidget()
        self.setCentralWidget(widget)
        main_layout = QVBoxLayout()
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)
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
        header.setStyleSheet("background-color: #2563eb; padding: 15px; border-radius: 8px;")
        header_label = QLabel("Sistema de Chamados - Administrativo")
        header_label.setStyleSheet("color: white; font-size: 22px; font-weight: bold;")
        header_layout.addWidget(header_label)
        main_layout.addWidget(header)

        init_db()

        main_layout.addWidget(QLabel("Chamados Abertos:", styleSheet="font-size: 18px; font-weight: bold; margin-top: 10px;"))
        self.chamados_widget = QWidget()
        self.chamados_layout = QVBoxLayout()
        self.chamados_widget.setLayout(self.chamados_layout)
        scroll = QScrollArea()
        scroll.setWidget(self.chamados_widget)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea {
                background-color: #ffffff;
                border: 2px solid #d1d5db;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        main_layout.addWidget(scroll)

        main_layout.addWidget(QLabel("Histórico:", styleSheet="font-size: 18px; font-weight: bold; margin-top: 10px;"))
        self.historico_widget = QWidget()
        self.historico_layout = QVBoxLayout()
        self.historico_widget.setLayout(self.historico_layout)
        scroll_historico = QScrollArea()
        scroll_historico.setWidget(self.historico_widget)
        scroll_historico.setWidgetResizable(True)
        scroll_historico.setMaximumHeight(200)
        scroll_historico.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_historico.setStyleSheet("""
            QScrollArea {
                background-color: #ffffff;
                border: 2px solid #d1d5db;
                border-radius: 8px;
                padding: 10px;
            }
        """)
        main_layout.addWidget(scroll_historico)

        main_layout.setStretch(0, 0)
        main_layout.setStretch(1, 0)
        main_layout.setStretch(2, 3)
        main_layout.setStretch(3, 0)
        main_layout.setStretch(4, 1)
        main_layout.setStretch(5, 0)

        self.audio_output_beep = QAudioOutput()
        self.player_beep = QMediaPlayer()
        self.player_beep.setAudioOutput(self.audio_output_beep)
        beep_path = resource_path("static/beep.mp3")
        if not os.path.exists(beep_path):
            print(f"Arquivo de áudio {beep_path} não encontrado!")
        self.player_beep.setSource(QUrl.fromLocalFile(beep_path))
        self.player_beep.setLoops(QMediaPlayer.Loops.Infinite)

        self.audio_output_plin = QAudioOutput()
        self.player_plin = QMediaPlayer()
        self.player_plin.setAudioOutput(self.audio_output_plin)
        plin_path = resource_path("static/plin.mp3")
        if not os.path.exists(plin_path):
            print(f"Arquivo de áudio {plin_path} não encontrado!")
        self.player_plin.setSource(QUrl.fromLocalFile(plin_path))
        self.player_plin.setLoops(1)

        footer_label = QLabel("Sistema de Chamados v2.0 | Desenvolvido por viniciusj", alignment=Qt.AlignmentFlag.AlignCenter)
        footer_label.setStyleSheet("font-size: 14px; color: #6b7280; margin-top: 10px;")
        main_layout.addWidget(footer_label)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.atualizar_chamados)
        self.timer.start(10000)

        self.ultimo_id_notificacao = None
        self.ultimo_numero_chamados = 0

        self.showMinimized()
        self.atualizar_chamados()

        self.server_thread = threading.Thread(target=self.start_server, daemon=True)
        self.server_thread.start()

    def start_server(self):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
                server.bind((HOST, PORT))
                server.listen()
                while True:
                    conn, addr = server.accept()
                    with conn:
                        data = conn.recv(1024)
                        if data:
                            QTimer.singleShot(0, self.atualizar_chamados)
        except Exception as e:
            print(f"Erro no servidor de socket: {e}")

    def atualizar_chamados(self):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()

            for i in reversed(range(self.chamados_layout.count())):
                self.chamados_layout.itemAt(i).widget().setParent(None)
            for i in reversed(range(self.historico_layout.count())):
                self.historico_layout.itemAt(i).widget().setParent(None)

            c.execute("SELECT id, nome_colaborador, motivo, local, status, assistente_id, tipo FROM chamados WHERE status NOT IN ('Encerrado', 'Lido')")
            chamados = c.fetchall()
            novos_chamados_assistencia = any(chamado[4] == "Aberto" and chamado[6] == "Assistência" for chamado in chamados)
            novos_chamados_notificacao = any(chamado[4] == "Aberto" and chamado[6] == "Notificação" for chamado in chamados)
            numero_chamados = len(chamados)

            if numero_chamados > self.ultimo_numero_chamados:
                self.showMaximized()
                self.raise_()
                self.activateWindow()
            self.ultimo_numero_chamados = numero_chamados

            if numero_chamados > 0:
                if novos_chamados_assistencia:
                    if self.player_beep.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                        print("Tocando beep.mp3 para Assistência")
                        self.player_beep.play()
                else:
                    if self.player_beep.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                        print("Parando beep.mp3 - Nenhum chamado de Assistência Aberto")
                        self.player_beep.stop()

                if novos_chamados_notificacao:
                    ultimo_chamado = max([chamado[0] for chamado in chamados if chamado[6] == "Notificação" and chamado[4] == "Aberto"], default=None)
                    if ultimo_chamado and self.ultimo_id_notificacao != ultimo_chamado:
                        if self.player_plin.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                            print("Tocando plin.mp3 para Notificação")
                            self.player_plin.play()
                            self.ultimo_id_notificacao = ultimo_chamado
                else:
                    print("Nenhum chamado de Notificação pendente")
            else:
                if self.player_beep.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                    print("Parando beep.mp3 - Nenhum chamado pendente")
                    self.player_beep.stop()

            for idx, chamado in enumerate(chamados):
                id, nome, motivo, local, status, assistente_id, tipo = chamado
                assistente_nome = ASSISTENTES.get(assistente_id, "Desconhecido")
                status_text = status if status == "Aberto" else f"{assistente_nome} está indo atender" if status == "Em atendimento" else f"{assistente_nome} está em reunião" if status == "Reunião" else f"{assistente_nome} está fora da sala"

                chamado_widget = QWidget()
                chamado_layout = QVBoxLayout()
                chamado_widget.setLayout(chamado_layout)
                chamado_widget.setStyleSheet("""
                    QWidget {
                        background-color: #ffffff;
                        border: 2px solid #e5e7eb;
                        border-radius: 8px;
                        padding: 10px;
                        margin-bottom: 5px;
                    }
                    QWidget:hover { background-color: #f9fafb; }
                """ if idx % 2 == 0 else """
                    QWidget {
                        background-color: #f9fafb;
                        border: 2px solid #e5e7eb;
                        border-radius: 8px;
                        padding: 10px;
                        margin-bottom: 5px;
                    }
                    QWidget:hover { background-color: #f3f4f6; }
                """)

                texto = f"ID: {id}<br>Nome: {nome}<br>Motivo: <b>{motivo}</b><br>Local: {local}<br>Tipo: {tipo}<br>Status: {status_text}<br>Assistente: <b>{assistente_nome}</b>"
                chamado_label = QLabel(texto)
                chamado_label.setStyleSheet("font-size: 17px; color: #374151;")
                chamado_label.setTextFormat(Qt.TextFormat.RichText)
                chamado_label.setWordWrap(True)
                chamado_layout.addWidget(chamado_label)

                button_layout = QHBoxLayout()
                if tipo == "Notificação" and status == "Aberto":
                    lido_btn = QPushButton("Lido")
                    lido_btn.setIcon(QIcon.fromTheme("dialog-ok"))
                    lido_btn.setStyleSheet("""
                        QPushButton {
                            background-color: #6b7280;
                            color: white;
                            padding: 8px 16px;
                            border-radius: 6px;
                            font-weight: 500;
                            font-size: 16px;
                            border: none;
                        }
                        QPushButton:hover {
                            background-color: #4b5563;
                        }
                    """)
                    lido_btn.clicked.connect(lambda checked, id=id: self.marcar_lido(id))
                    button_layout.addWidget(lido_btn)
                elif tipo == "Assistência":
                    assumir_btn = QPushButton("Assumir")
                    assumir_btn.setIcon(QIcon.fromTheme("dialog-ok"))
                    assumir_btn.setStyleSheet("""
                        QPushButton {
                            background-color: #2563eb;
                            color: white;
                            padding: 8px 16px;
                            border-radius: 6px;
                            font-weight: 500;
                            font-size: 16px;
                            border: none;
                        }
                        QPushButton:hover {
                            background-color: #1d4ed8;
                        }
                        QPushButton:disabled {
                            background-color: #9ca3af;
                            color: #e5e7eb;
                        }
                    """)
                    assumir_btn.setEnabled(status in ["Aberto", "Reunião", "Fora da sala"])
                    assumir_btn.clicked.connect(lambda checked, id=id: self.assumir_chamado(id))
                    button_layout.addWidget(assumir_btn)

                    reuniao_btn = QPushButton("Reunião")
                    reuniao_btn.setIcon(QIcon.fromTheme("dialog-cancel"))
                    reuniao_btn.setStyleSheet("""
                        QPushButton {
                            background-color: #dc2626;
                            color: white;
                            padding: 8px 16px;
                            border-radius: 6px;
                            font-weight: 500;
                            font-size: 16px;
                            border: none;
                        }
                        QPushButton:hover {
                            background-color: #b91c1c;
                        }
                        QPushButton:disabled {
                            background-color: #9ca3af;
                            color: #e5e7eb;
                        }
                    """)
                    reuniao_btn.setEnabled(status == "Aberto")
                    reuniao_btn.clicked.connect(lambda checked, id=id: self.marcar_reuniao(id))
                    button_layout.addWidget(reuniao_btn)

                    fora_sala_btn = QPushButton("Fora da sala")
                    fora_sala_btn.setIcon(QIcon.fromTheme("dialog-cancel"))
                    fora_sala_btn.setStyleSheet("""
                        QPushButton {
                            background-color: #f97316;
                            color: white;
                            padding: 8px 16px;
                            border-radius: 6px;
                            font-weight: 500;
                            font-size: 16px;
                            border: none;
                        }
                        QPushButton:hover {
                            background-color: #ea580c;
                        }
                        QPushButton:disabled {
                            background-color: #9ca3af;
                            color: #e5e7eb;
                        }
                    """)
                    fora_sala_btn.setEnabled(status == "Aberto")
                    fora_sala_btn.clicked.connect(lambda checked, id=id: self.marcar_fora_sala(id))
                    button_layout.addWidget(fora_sala_btn)

                chamado_layout.addLayout(button_layout)
                self.chamados_layout.addWidget(chamado_widget)

            df = pd.read_sql_query("SELECT id, nome_colaborador, motivo, local, data_abertura, data_assumido, data_chegada, data_encerramento, assistente, tipo, status, reuniao_clicado, fora_sala_clicado FROM chamados", conn)
            df = df.sort_values('id')
            df.to_excel(EXCEL_PATH, index=False)
            print(f"Excel atualizado em {EXCEL_PATH}")

            c.execute("SELECT id, nome_colaborador, motivo, local, data_encerramento, assistente, tipo FROM chamados WHERE status IN ('Encerrado', 'Lido') ORDER BY id DESC")
            historico = c.fetchall()
            for idx, chamado in enumerate(historico):
                id, nome, motivo, local, data_encerramento, assistente, tipo = chamado
                texto = f"ID: {id} | Nome: {nome} | Motivo: {motivo} | Local: {local} | Tipo: {tipo} | Atendido por: {assistente} | Data: {data_encerramento}"
                historico_widget = QWidget()
                historico_widget.setStyleSheet("""
                    QWidget {
                        background-color: #ffffff;
                        border: 2px solid #e5e7eb;
                        border-radius: 8px;
                        padding: 10px;
                        margin-bottom: 5px;
                    }
                    QWidget:hover { background-color: #f9fafb; }
                """ if idx % 2 == 0 else """
                    QWidget {
                        background-color: #f9fafb;
                        border: 2px solid #e5e7eb;
                        border-radius: 8px;
                        padding: 10px;
                        margin-bottom: 5px;
                    }
                    QWidget:hover { background-color: #f3f4f6; }
                """)
                historico_widget.setLayout(QHBoxLayout())
                historico_widget.layout().addWidget(QLabel(texto, styleSheet="font-size: 15px; color: #374151;"))
                self.historico_layout.addWidget(historico_widget)

            conn.close()
        except Exception as e:
            print(f"Erro ao atualizar chamados: {e}")

    def assumir_chamado(self, id):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            data_assumido = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            c.execute("UPDATE chamados SET status = 'Em atendimento', data_assumido = ? WHERE id = ?", 
                      (data_assumido, id))
            conn.commit()
            conn.close()
            self.atualizar_chamados()
        except Exception as e:
            print(f"Erro ao assumir chamado: {e}")

    def marcar_reuniao(self, id):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("UPDATE chamados SET status = 'Reunião', reuniao_clicado = 'SIM' WHERE id = ?", (id,))
            conn.commit()
            conn.close()
            self.atualizar_chamados()
        except Exception as e:
            print(f"Erro ao marcar como reunião: {e}")

    def marcar_fora_sala(self, id):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("UPDATE chamados SET status = 'Fora da sala', fora_sala_clicado = 'SIM' WHERE id = ?", (id,))
            conn.commit()
            conn.close()
            self.atualizar_chamados()
        except Exception as e:
            print(f"Erro ao marcar como fora da sala: {e}")

    def marcar_lido(self, id):
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("SELECT assistente_id FROM chamados WHERE id = ?", (id,))
            assistente_id = c.fetchone()[0]
            assistente_nome = ASSISTENTES.get(assistente_id, "Desconhecido")
            c.execute("UPDATE chamados SET status = 'Lido', data_encerramento = ?, assistente = ? WHERE id = ?", 
                      (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), assistente_nome, id))
            conn.commit()
            conn.close()
            self.atualizar_chamados()
        except Exception as e:
            print(f"Erro ao marcar como lido: {e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = AdministrativoWindow()
    window.show()
    sys.exit(app.exec())