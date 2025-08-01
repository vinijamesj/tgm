from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
import json
import os
import shutil
from openpyxl import Workbook
from datetime import datetime

app = Flask(__name__)

# Definir caminhos fixos
DB_PATH = r"Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\17 - ABERTURA V3\\instance\\rotor.db"
DIR_EXCEL = r"Q:\\PUBLIC\\BR_SC_JGS_WM_FABRICACAO_MAQUINAS_AT\\Montagem de Turbinas Hidráulicas\\12 - PROGRAMA DE ESTÁGIO\\ANO 2025\\17 - ABERTURA V3\\CLIENTES"

# Configurar o banco de dados
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DB_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'sua-chave-secreta-aqui'
db = SQLAlchemy(app)

# Variável global para armazenar o IP
_IP_ADDRESS = None

def get_ip_address():
    global _IP_ADDRESS
    if _IP_ADDRESS is None:
        while True:
            ip_address = input("Digite o endereço IPv4 para rodar a aplicação (ex: 192.168.19.136): ")
            parts = ip_address.split('.')
            if len(parts) == 4 and all(part.isdigit() and 0 <= int(part) <= 255 for part in parts):
                _IP_ADDRESS = ip_address
                break
            print("Endereço IPv4 inválido. Tente novamente (ex: 192.168.19.136).")
    return _IP_ADDRESS

print(f"Pasta de armazenamento de arquivos Excel (CLIENTES): {DIR_EXCEL}")
print(f"Caminho do banco de dados: {DB_PATH}")

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

class RotorMatrix(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_name = db.Column(db.String(100), nullable=False)
    pep_id = db.Column(db.String(50), nullable=False)
    num_blades = db.Column(db.Integer, nullable=False)
    num_points = db.Column(db.Integer, nullable=False)
    analysis_type = db.Column(db.String(20), nullable=False, default='Abertura')  # New column
    data = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='OPEN', nullable=False)
    marked_cells = db.Column(db.Text, default='[]', nullable=False)
    nominal_values = db.Column(db.Text, default='[]', nullable=False)
    __table_args__ = (db.UniqueConstraint('client_name', 'pep_id', name='unique_client_pep'),)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

with app.app_context():
    db.create_all()

def save_to_excel(matrix, uniformity_status=None, similarity_status=None):
    wb = Workbook()
    ws = wb.active
    ws.append(['Cliente', matrix.client_name])
    ws.append(['ID-PEP', matrix.pep_id])
    ws.append(['Tipo de Análise', matrix.analysis_type])  # Include analysis type
    ws.append(['Status', matrix.status])
    if uniformity_status and similarity_status:
        ws.append(['Uniformidade', uniformity_status])
        ws.append(['Similaridade', similarity_status])
    ws.append([])
    
    nominal_values = json.loads(matrix.nominal_values)
    data = json.loads(matrix.data)
    marked_cells = json.loads(matrix.marked_cells)
    column_averages = []
    for col in range(matrix.num_points):
        values = [float(data[row][col]) for row in range(matrix.num_blades) if data[row][col] not in ['', None]]
        avg = sum(values) / len(values) if values else 0
        column_averages.append(round(avg, 2))
    
    headers = ['Pá / Blade'] + [f'Pt {i+1}' for i in range(matrix.num_points)]
    ws.append([''] + [f'Nominal: {val}' if val else 'Nominal: -' for val in nominal_values])
    ws.append([''] + [f'Média: {avg}' for avg in column_averages])
    ws.append(headers)
    
    for i in range(matrix.num_blades):
        row = [f'{i+1:02d} / {(i+2 if i+2 <= matrix.num_blades else 1):02d}']
        row.extend(data[i])
        ws.append(row)
    
    client_folder = os.path.join(DIR_EXCEL, matrix.client_name)
    os.makedirs(client_folder, exist_ok=True)
    file_path = os.path.join(client_folder, f'{matrix.client_name}_{matrix.pep_id}.xlsx')
    wb.save(file_path)

def is_matrix_filled(matrix_data):
    return all(all(val != '' for val in row) for row in matrix_data)

def are_nominal_values_filled(nominal_values):
    return all(val != '' for val in nominal_values)

@app.route('/', methods=['GET', 'POST'])
@app.route('/matrix/<int:matrix_id>', methods=['GET', 'POST'])
def main(matrix_id=None):
    if request.method == 'POST' and 'client_name' in request.form:
        client_name = request.form['client_name']
        pep_id = request.form['pep_id']
        num_blades = int(request.form['num_blades'])
        num_points = int(request.form['num_points'])
        analysis_type = request.form['analysis_type']  # Get analysis type from form

        existing_matrix = RotorMatrix.query.filter_by(client_name=client_name, pep_id=pep_id).first()
        if existing_matrix:
            return redirect(url_for('main', matrix_id=existing_matrix.id))

        data = [['' for _ in range(num_points)] for _ in range(num_blades)]
        nominal_values = [''] * num_points
        matrix = RotorMatrix(
            client_name=client_name,
            pep_id=pep_id,
            num_blades=num_blades,
            num_points=num_points,
            analysis_type=analysis_type,  # Set analysis type
            data=json.dumps(data),
            status='OPEN',
            marked_cells='[]',
            nominal_values=json.dumps(nominal_values)
        )
        db.session.add(matrix)
        db.session.commit()
        save_to_excel(matrix)
        matrix_id = matrix.id
        return redirect(url_for('main', matrix_id=matrix_id))

    if request.method == 'POST' and matrix_id:
        matrix = RotorMatrix.query.get_or_404(matrix_id)
        data = json.loads(matrix.data)
        if 'analyze' in request.form:
            nominal_values = json.loads(request.form.get('nominal_values', '[]'))
            if len(nominal_values) != matrix.num_points:
                flash('Preencha todos os valores nominais.', 'warning')
                return redirect(url_for('main', matrix_id=matrix_id))
            if is_matrix_filled(data) and are_nominal_values_filled(nominal_values):
                matrix.nominal_values = json.dumps(nominal_values)
                matrix.status = 'ANALYZED'
                marked_cells = []
                column_averages = []
                for col in range(matrix.num_points):
                    values = [float(data[row][col]) for row in range(matrix.num_blades) if data[row][col] not in ['', None]]
                    avg = sum(values) / len(values) if values else 0
                    column_averages.append(avg)
                
                # Calcular variações para uniformidade
                percent_variations = [[None for _ in range(matrix.num_points)] for _ in range(matrix.num_blades)]
                for row in range(matrix.num_blades):
                    for col in range(matrix.num_points):
                        if data[row][col] not in ['', None] and column_averages[col] != 0:
                            value = float(data[row][col])
                            variation = ((value / column_averages[col]) - 1) * 100
                            percent_variations[row][col] = round(variation, 2)
                            if matrix.analysis_type == 'Espessura':
                                # Espessura color rules
                                if -7.5 <= variation <= 7.5:
                                    marked_cells.append([row, col, 'green'])
                                elif (-15 <= variation < -7.5) or (7.5 < variation <= 15):
                                    marked_cells.append([row, col, 'yellow'])
                                else:
                                    marked_cells.append([row, col, 'red'])
                            else:
                                # Abertura color rules (existing logic)
                                if variation >= 0:
                                    if variation <= 1.75:
                                        marked_cells.append([row, col, 'green'])
                                    elif variation <= 3.5:
                                        marked_cells.append([row, col, 'yellow'])
                                    else:
                                        marked_cells.append([row, col, 'red'])
                                else:
                                    if variation >= -1:
                                        marked_cells.append([row, col, 'green'])
                                    elif variation >= -2:
                                        marked_cells.append([row, col, 'yellow'])
                                    else:
                                        marked_cells.append([row, col, 'red'])
                
                matrix.marked_cells = json.dumps(marked_cells)
                
                # Calcular uniformidade
                total_cells = matrix.num_blades * matrix.num_points
                yellow_cells = sum(1 for cell in marked_cells if cell[2] == 'yellow')
                red_cells = sum(1 for cell in marked_cells if cell[2] == 'red')
                yellow_percentage = (yellow_cells / total_cells) * 100 if total_cells > 0 else 0
                red_percentage = (red_cells / total_cells) * 100 if total_cells > 0 else 0
                uniformity_status = 'Reprovado' if (yellow_percentage > 25 or red_cells > 0) else 'Aprovado'

                # Calcular variações nominais para similaridade
                nominal_variations = [None] * matrix.num_points
                nominal_colors = []
                for col in range(matrix.num_points):
                    if nominal_values[col] not in ['', None] and float(nominal_values[col]) != 0:
                        variation = ((column_averages[col] / float(nominal_values[col])) - 1) * 100
                        variation = round(variation, 2)
                        if matrix.analysis_type == 'Espessura':
                            # Espessura color rules for similarity
                            if -7.5 <= variation <= 7.5:
                                color = 'green'
                            elif (-15 <= variation < -7.5) or (7.5 < variation <= 15):
                                color = 'yellow'
                            else:
                                color = 'red'
                        else:
                            # Abertura color rules (existing logic)
                            if variation >= 0:
                                if variation <= 1:
                                    color = 'green'
                                elif variation <= 2:
                                    color = 'yellow'
                                else:
                                    color = 'red'
                            else:
                                if variation >= -0.5:
                                    color = 'green'
                                elif variation >= -1:
                                    color = 'yellow'
                                else:
                                    color = 'red'
                        nominal_variations[col] = [variation, color]
                        nominal_colors.append(color)
                    else:
                        nominal_variations[col] = [None, None]
                        nominal_colors.append(None)

                # Calcular similaridade
                total_columns = matrix.num_points
                yellow_columns = sum(1 for color in nominal_colors if color == 'yellow')
                red_columns = sum(1 for color in nominal_colors if color == 'red')
                yellow_columns_percentage = (yellow_columns / total_columns) * 100 if total_columns > 0 else 0
                red_columns_percentage = (red_columns / total_columns) * 100 if total_columns > 0 else 0
                similarity_status = 'Reprovado' if (yellow_columns_percentage > 25 or red_columns > 0) else 'Aprovado'

                matrix.marked_cells = json.dumps(marked_cells)
                db.session.commit()
                save_to_excel(matrix, uniformity_status, similarity_status)
                flash(f'Matriz analisada, valores nominais salvos e células marcadas automaticamente. '
                      f'Uniformidade: {uniformity_status}, Similaridade: {similarity_status}', 'success')
                return redirect(url_for('main', matrix_id=matrix_id))
            else:
                flash('Preencha todos os campos da matriz e valores nominais antes de analisar.', 'warning')
                return redirect(url_for('main', matrix_id=matrix_id))
        elif 'edit' in request.form:
            matrix.status = 'OPEN'
            db.session.commit()
            save_to_excel(matrix)
            flash('Matriz reaberta para edição.', 'success')
            return redirect(url_for('main', matrix_id=matrix_id))
        elif 'finalize' in request.form:
            matrix.status = 'FINISHED'
            db.session.commit()
            save_to_excel(matrix)
            flash('Matriz finalizada com sucesso.', 'success')
            return redirect(url_for('main'))
        elif 'remove' in request.form:
            client_folder = os.path.join(DIR_EXCEL, matrix.client_name)
            if os.path.exists(client_folder):
                shutil.rmtree(client_folder)
            db.session.delete(matrix)
            db.session.commit()
            flash('Matriz removida.', 'success')
            return redirect(url_for('main'))
        elif 'row' in request.form:
            row = int(request.form['row'])
            col = int(request.form['col'])
            value = request.form['value'].replace(',', '.')
            data[row][col] = value
            matrix.data = json.dumps(data)
            marked_cells = json.loads(matrix.marked_cells)
            marked_cells = [cell for cell in marked_cells if cell[0] != row or cell[1] != col]
            matrix.marked_cells = json.dumps(marked_cells)
            db.session.commit()
            save_to_excel(matrix)
            return jsonify({'success': True})

    matrices = RotorMatrix.query.all()
    matrix = RotorMatrix.query.get(matrix_id) if matrix_id else None
    matrix_data = json.loads(matrix.data) if matrix else None
    marked_cells = json.loads(matrix.marked_cells) if matrix else []
    nominal_values = json.loads(matrix.nominal_values) if matrix else []

    column_averages = []
    percent_variations = []
    nominal_variations = []
    uniformity_status = None
    similarity_status = None
    if matrix_data and matrix and (matrix.status in ['ANALYZED', 'FINISHED'] or marked_cells):
        for col in range(matrix.num_points):
            values = [float(matrix_data[row][col]) for row in range(matrix.num_blades) if matrix_data[row][col] not in ['', None]]
            avg = sum(values) / len(values) if values else 0
            column_averages.append(round(avg, 2))
        
        percent_variations = [[None for _ in range(matrix.num_points)] for _ in range(matrix.num_blades)]
        for row in range(matrix.num_blades):
            for col in range(matrix.num_points):
                if matrix_data[row][col] not in ['', None] and column_averages[col] != 0:
                    value = float(matrix_data[row][col])
                    variation = ((value / column_averages[col]) - 1) * 100
                    percent_variations[row][col] = round(variation, 2)
        
        nominal_variations = [None] * matrix.num_points
        nominal_colors = []
        for col in range(matrix.num_points):
            if nominal_values[col] not in ['', None] and float(nominal_values[col]) != 0:
                variation = ((column_averages[col] / float(nominal_values[col])) - 1) * 100
                variation = round(variation, 2)
                if matrix.analysis_type == 'Espessura':
                    if -7.5 <= variation <= 7.5:
                        color = 'green'
                    elif (-15 <= variation < -7.5) or (7.5 < variation <= 15):
                        color = 'yellow'
                    else:
                        color = 'red'
                else:
                    if variation >= 0:
                        if variation <= 1:
                            color = 'green'
                        elif variation <= 2:
                            color = 'yellow'
                        else:
                            color = 'red'
                    else:
                        if variation >= -0.5:
                            color = 'green'
                        elif variation >= -1:
                            color = 'yellow'
                        else:
                            color = 'red'
                nominal_variations[col] = [variation, color]
                nominal_colors.append(color)
            else:
                nominal_variations[col] = [None, None]
                nominal_colors.append(None)

        total_cells = matrix.num_blades * matrix.num_points
        yellow_cells = sum(1 for cell in marked_cells if cell[2] == 'yellow')
        red_cells = sum(1 for cell in marked_cells if cell[2] == 'red')
        yellow_percentage = (yellow_cells / total_cells) * 100 if total_cells > 0 else 0
        red_percentage = (red_cells / total_cells) * 100 if total_cells > 0 else 0
        uniformity_status = 'Reprovado' if (yellow_percentage > 25 or red_cells > 0) else 'Aprovado'

        total_columns = matrix.num_points
        yellow_columns = sum(1 for color in nominal_colors if color == 'yellow')
        red_columns = sum(1 for color in nominal_colors if color == 'red')
        yellow_columns_percentage = (yellow_columns / total_columns) * 100 if total_columns > 0 else 0
        red_columns_percentage = (red_columns / total_columns) * 100 if total_columns > 0 else 0
        similarity_status = 'Reprovado' if (yellow_columns_percentage > 25 or red_columns > 0) else 'Aprovado'

    open_matrices = [m for m in matrices if m.status == 'OPEN']
    analyzed_matrices = [m for m in matrices if m.status == 'ANALYZED']
    finished_matrices = [m for m in matrices if m.status == 'FINISHED']

    notifications = Notification.query.order_by(Notification.created_at.desc()).all()
    unread_count = Notification.query.filter_by(is_read=False).count()

    return render_template('index.html',
                         open_matrices=open_matrices,
                         analyzed_matrices=analyzed_matrices,
                         finished_matrices=finished_matrices,
                         matrix=matrix,
                         matrix_data=matrix_data,
                         matrix_id=matrix_id,
                         notifications=notifications,
                         unread_count=unread_count,
                         marked_cells=marked_cells,
                         nominal_values=nominal_values,
                         column_averages=column_averages,
                         percent_variations=percent_variations,
                         nominal_variations=nominal_variations,
                         uniformity_status=uniformity_status,
                         similarity_status=similarity_status)

@app.route('/create_notification', methods=['POST'])
def create_notification():
    author = request.form.get('author')
    message = request.form.get('message')
    if author and message:
        notification = Notification(author=author.strip(), message=message.strip())
        db.session.add(notification)
        db.session.commit()
        flash('Notificação criada com sucesso.', 'success')
    else:
        flash('Preencha todos os campos da notificação.', 'warning')
    return redirect(url_for('main'))

@app.route('/mark_notification_read/<int:notification_id>', methods=['POST'])
def mark_notification_read(notification_id):
    notification = Notification.query.get_or_404(notification_id)
    notification.is_read = True
    db.session.commit()
    return redirect(url_for('main'))

if __name__ == '__main__':
    ip_address = get_ip_address()
    app.run(host=ip_address, port=5000, debug=False)