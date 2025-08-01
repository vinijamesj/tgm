from flask import Flask, render_template, request, redirect, url_for, jsonify, make_response
from flask_sqlalchemy import SQLAlchemy
import re
from datetime import datetime
import pytz

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///estoque.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

BRASILIA_TZ = pytz.timezone('America/Sao_Paulo')

# Modelos
class Estoque(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(50), nullable=False)

class Celula(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    estoque_id = db.Column(db.Integer, db.ForeignKey('estoque.id'), nullable=False)
    linha = db.Column(db.Integer, nullable=False)
    coluna = db.Column(db.Integer, nullable=False)
    estoque = db.relationship('Estoque', backref='celulas')

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    celula_id = db.Column(db.Integer, db.ForeignKey('celula.id'), nullable=False)
    container_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=True)
    projeto_id = db.Column(db.String(50), nullable=False)
    ordem_id = db.Column(db.String(50), nullable=False)
    material_id = db.Column(db.String(50), nullable=True)
    produto_id = db.Column(db.String(50), nullable=True)
    nome = db.Column(db.String(100), nullable=False)
    quantidade = db.Column(db.Float, nullable=False)
    unidade = db.Column(db.String(20), nullable=True)
    tipo = db.Column(db.String(20), default='item')
    volume = db.Column(db.String(20), nullable=True)
    sistema = db.Column(db.String(50), nullable=True)
    data_adicionado = db.Column(db.DateTime, default=db.func.current_timestamp())
    data_removido = db.Column(db.DateTime, nullable=True)
    pendente = db.Column(db.Boolean, default=False)
    packlist_items = db.relationship('PacklistItem', backref='packlist', lazy=True, cascade="all, delete-orphan")
    itens_no_container = db.relationship('Item', backref=db.backref('container', remote_side=[id]), lazy=True)

class PacklistItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    packlist_id = db.Column(db.Integer, db.ForeignKey('item.id'), nullable=False)
    projeto_id = db.Column(db.String(50), nullable=False)
    ordem_id = db.Column(db.String(50), nullable=False)
    produto_id = db.Column(db.String(50), nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    quantidade = db.Column(db.Float, nullable=False)
    unidade = db.Column(db.String(20), nullable=False)
    data_removido = db.Column(db.DateTime, nullable=True)

# Função para validar números (apenas inteiros, para ordem_id e material_id)
def validar_numero_inteiro(valor):
    if not valor:
        return False
    return re.match(r'^\d+$', valor.strip()) is not None

# Função para validar Projeto ID (formato XXX-XXXXXXX-XX ou número inteiro)
def validar_projeto_id(valor):
    if not valor:
        return False
    # Aceita formato XXX-XXXXXXX-XX ou apenas números inteiros
    return re.match(r'^\d{3}-\d{7}-\d{2}$', valor.strip()) is not None or re.match(r'^\d+$', valor.strip()) is not None

# Função para obter a localização de uma célula
def get_localizacao(celula):
    estoque = db.session.get(Estoque, celula.estoque_id)
    estoque_letra = estoque.nome.split()[1]
    
    if estoque.nome == 'Estoque A':
        colunas_por_linha = 4
    elif estoque.nome == 'Estoque B':
        colunas_por_linha = 6
    elif estoque.nome == 'Estoque C':
        colunas_por_linha = 10
    
    celula_numero = celula.linha * colunas_por_linha + celula.coluna + 1
    return f"{estoque_letra}-{celula_numero}"

# Função para verificar pendência no container
def tem_pendencia_no_container(container_id):
    return Item.query.filter_by(container_id=container_id, tipo='packlist', data_removido=None, pendente=True).count() > 0

# Rotas
@app.route('/')
def index():
    estoques = Estoque.query.all()
    ordem_id = request.args.get('ordem_id')
    projeto_id = request.args.get('projeto_id')
    volume = request.args.get('volume')
    resultados = []
    mensagem = None
    
    if ordem_id or projeto_id or volume:
        if ordem_id:
            ordem_id = ordem_id.strip()
        
        query_containers = db.session.query(Item, Celula, Estoque) \
            .join(Celula, Item.celula_id == Celula.id) \
            .join(Estoque, Celula.estoque_id == Estoque.id) \
            .filter(Item.data_removido.is_(None), Item.tipo.in_(['caixa', 'pallet']))
        
        if projeto_id or ordem_id:
            subquery_packlists = Item.query.filter(Item.tipo == 'packlist', Item.data_removido.is_(None))
            if projeto_id:
                subquery_packlists = subquery_packlists.filter(Item.projeto_id == projeto_id)
            if ordem_id:
                subquery_packlists = subquery_packlists.filter(Item.ordem_id == ordem_id)
            
            query_containers = query_containers.filter(
                db.or_(
                    db.and_(
                        Item.projeto_id == projeto_id if projeto_id else True,
                        Item.ordem_id == ordem_id if ordem_id else True
                    ),
                    Item.id.in_(subquery_packlists.with_entities(Item.container_id))
                )
            )
        
        if volume:
            query_containers = query_containers.filter(Item.volume == volume)
        
        resultados_containers = query_containers.all()
        
        for item, celula, estoque in resultados_containers:
            if volume and not ordem_id and not projeto_id:
                resultados.append((item, celula, estoque, None))
            elif projeto_id and not ordem_id:
                packlists = Item.query.filter(
                    Item.container_id == item.id,
                    Item.tipo == 'packlist',
                    Item.data_removido.is_(None)
                ).all()
                if not packlists:
                    resultados.append((item, celula, estoque, {'ordem_id': item.ordem_id if item.ordem_id != '0' else ''}))
                for packlist in packlists:
                    resultados.append((item, celula, estoque, {
                        'ordem_id': packlist.ordem_id,
                        'tem_pendencia': packlist.pendente
                    }))
            elif ordem_id:
                packlist = Item.query.filter(
                    Item.container_id == item.id,
                    Item.tipo == 'packlist',
                    Item.data_removido.is_(None),
                    Item.ordem_id == ordem_id
                ).first()
                packlist_info = None
                if packlist:
                    packlist_info = {
                        'ordem_id': packlist.ordem_id,
                        'material_id': packlist.material_id or '',
                        'sistema': packlist.sistema or '',
                        'quantidade': packlist.quantidade,
                        'tem_pendencia': packlist.pendente
                    }
                resultados.append((item, celula, estoque, packlist_info))
            else:
                resultados.append((item, celula, estoque, {'ordem_id': item.ordem_id if item.ordem_id != '0' else ''}))
        
        if not resultados:
            if projeto_id and not ordem_id and not volume:
                mensagem = "Projeto não encontrado!"
            elif ordem_id and not projeto_id and not volume:
                mensagem = "Ordem não encontrada!"
            elif volume and not projeto_id and not ordem_id:
                mensagem = "Volume não encontrado!"
            else:
                mensagem = "Nenhum resultado encontrado para a combinação especificada!"
    
    return render_template('index.html', estoques=estoques, resultados=resultados, 
                         ordem_id=ordem_id, projeto_id=projeto_id, volume=volume, 
                         mensagem=mensagem)

@app.route('/estoque/<int:estoque_id>')
def estoque(estoque_id):
    estoque = db.session.get(Estoque, estoque_id)
    if not estoque:
        return "Estoque não encontrado", 404
    celulas = Celula.query.filter_by(estoque_id=estoque_id).order_by(Celula.linha, Celula.coluna).all()
    celula_itens = {celula.id: Item.query.filter_by(celula_id=celula.id, data_removido=None).filter(Item.tipo.in_(['caixa', 'pallet'])).count() for celula in celulas}
    return render_template('estoque.html', estoque=estoque, celulas=celulas, celula_itens=celula_itens)

@app.route('/celula/<int:celula_id>', methods=['GET', 'POST'])
def celula(celula_id):
    celula = db.session.get(Celula, celula_id)
    if not celula:
        return jsonify({'status': 'error', 'message': 'Célula não encontrada'}), 404
    
    if request.method == 'POST':
        tipo = request.form.get('tipo', 'caixa')
        projeto_id = request.form.get('projeto_id')
        
        errors = {}
        if not validar_projeto_id(projeto_id):
            errors['projeto_id'] = "Preencha o campo Projeto ID corretamente (formato: XXX-XXXXXXX-XX)"
        
        if tipo in ['caixa', 'pallet']:
            nome = request.form.get('nome')
            volume = request.form.get('volume')
            ordem_id = request.form.get('ordem_id', '0')
            if not nome:
                errors['nome'] = "Preencha o campo Obra corretamente"
            if not volume:
                errors['volume'] = "Preencha o campo Volume corretamente"
            if errors:
                return jsonify({'status': 'error', 'errors': errors, 'message': 'Falha ao adicionar. Verifique os campos.'}), 400
            
            novo_container = Item(
                celula_id=celula.id,
                projeto_id=projeto_id,
                ordem_id=ordem_id,
                nome=nome,
                quantidade=1,
                volume=volume,
                tipo=tipo
            )
            db.session.add(novo_container)
            db.session.commit()
            return jsonify({
                'status': 'success',
                'redirect': url_for('celula', celula_id=celula_id),
                'message': f'{tipo.capitalize()} adicionada com sucesso!'
            })
        elif tipo == 'packlist':
            container_id = request.form.get('container_id')
            mode = request.form.get('mode', 'single')  # single ou bulk
            
            # Validar container
            container = db.session.get(Item, container_id)
            if not container or container.tipo not in ['caixa', 'pallet'] or container.data_removido:
                return jsonify({'status': 'error', 'message': 'Container inválido ou não encontrado'}), 400
            
            if mode == 'single':
                ordem_id = request.form.get('ordem_id')
                material_id = request.form.get('material_id')
                sistema = request.form.get('sistema')
                pendente = request.form.get('pendente', 'Sem') == 'Com'
                
                errors = {}
                if not ordem_id or not validar_numero_inteiro(ordem_id):
                    errors['ordem_id'] = "Preencha o campo Ordem ID corretamente (apenas números inteiros)"
                if not material_id or not validar_numero_inteiro(material_id):
                    errors['material_id'] = "Preencha o campo Material ID corretamente (apenas números inteiros)"
                if not sistema:
                    errors['sistema'] = "Preencha o campo Sistema corretamente"
                
                if errors:
                    return jsonify({
                        'status': 'error',
                        'errors': errors,
                        'message': 'Falha ao adicionar Packlist. Verifique os campos.'
                    }), 400
                
                packlist = Item(
                    celula_id=celula.id,
                    container_id=container_id,
                    projeto_id=projeto_id,
                    ordem_id=ordem_id,
                    material_id=material_id,
                    nome=f"Packlist Ordem {ordem_id}",
                    quantidade=1,
                    sistema=sistema,
                    tipo='packlist',
                    pendente=pendente
                )
                db.session.add(packlist)
                db.session.commit()
                message = 'Packlist adicionada com sucesso!'
                if pendente:
                    message += ' (Com pendência)'
                return jsonify({
                    'status': 'success',
                    'redirect': url_for('celula', celula_id=celula_id),
                    'message': message,
                    'pendente': pendente
                })
            elif mode == 'bulk':
                packlists_data = request.form.get('packlists_data')
                
                # Converter tabs para vírgulas
                packlists_data = packlists_data.replace('\t', ',')
                
                if not packlists_data:
                    errors['packlists_data'] = "Preencha os dados das packlists corretamente"
                    return jsonify({'status': 'error', 'errors': errors, 'message': 'Falha ao adicionar. Verifique os campos.'}), 400
                
                lines = packlists_data.strip().split('\n')
                added_packlists = 0
                pendente_count = 0
                errors = {}
                
                for i, line in enumerate(lines, 1):
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        columns = line.split(',')
                        if len(columns) != 4:
                            errors[f'packlists_data_line_{i}'] = f"Linha {i} inválida: deve conter exatamente 4 colunas (Ordem ID, Material ID, Sistema, Pendência)"
                            continue
                        
                        ordem_id, material_id, sistema, pendente = columns
                        ordem_id = ordem_id.strip()
                        material_id = material_id.strip()
                        sistema = sistema.strip()
                        pendente = pendente.strip()
                        
                        # Validações
                        if not validar_numero_inteiro(ordem_id):
                            errors[f'packlists_data_line_{i}'] = f"Ordem ID inválido na linha {i}: {ordem_id}"
                            continue
                        if not validar_numero_inteiro(material_id):
                            errors[f'packlists_data_line_{i}'] = f"Material ID inválido na linha {i}: {material_id}"
                            continue
                        if not sistema:
                            errors[f'packlists_data_line_{i}'] = f"Sistema não informado na linha {i}"
                            continue
                        if pendente not in ['Com', 'Sem']:
                            errors[f'packlists_data_line_{i}'] = f"Pendência deve ser 'Com' ou 'Sem' na linha {i}: {pendente}"
                            continue
                        
                        # Criar packlist
                        packlist = Item(
                            celula_id=celula.id,
                            container_id=container_id,
                            projeto_id=projeto_id,
                            ordem_id=ordem_id,
                            material_id=material_id,
                            nome=f"Packlist Ordem {ordem_id}",
                            quantidade=1,
                            sistema=sistema,
                            tipo='packlist',
                            pendente=pendente == 'Com'
                        )
                        db.session.add(packlist)
                        added_packlists += 1
                        if pendente == 'Com':
                            pendente_count += 1
                    
                    except ValueError as e:
                        errors[f'packlists_data_line_{i}'] = f"Erro ao processar linha {i}: {str(e)}"
                        continue
                
                if errors:
                    return jsonify({
                        'status': 'error',
                        'errors': errors,
                        'message': 'Falha ao adicionar algumas packlists. Verifique os erros.'
                    }), 400
                
                db.session.commit()
                message = f"{added_packlists} packlist(s) adicionada(s) com sucesso!"
                if pendente_count > 0:
                    message += f" {pendente_count} com pendência."
                
                return jsonify({
                    'status': 'success',
                    'redirect': url_for('celula', celula_id=celula_id),
                    'message': message,
                    'pendente': pendente_count > 0
                })
    
    itens = Item.query.filter_by(celula_id=celula_id, data_removido=None).all()
    itens_com_pendencia = {}
    for item in itens:
        if item.tipo == 'packlist':
            itens_com_pendencia[item.id] = item.pendente
        elif item.tipo in ['caixa', 'pallet']:
            itens_com_pendencia[item.id] = tem_pendencia_no_container(item.id)
        else:
            itens_com_pendencia[item.id] = False
    estoques = Estoque.query.all()
    response = make_response(render_template('celula.html', celula=celula, itens=itens, itens_com_pendencia=itens_com_pendencia, estoques=estoques))
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

@app.route('/editar_item/<int:item_id>', methods=['GET', 'POST'])
def editar_item(item_id):
    item = db.session.get(Item, item_id)
    if not item:
        return "Item não encontrado", 404
    if request.method == 'POST':
        if item.tipo in ['caixa', 'pallet']:
            projeto_id = request.form.get('projeto_id')
            nome = request.form.get('nome')
            volume = request.form.get('volume')
            if not validar_projeto_id(projeto_id):
                return "Projeto ID deve ser no formato XXX-XXXXXXX-XX.", 400
            if not nome:
                return "Preencha o campo Obra corretamente.", 400
            if not volume:
                return "Preencha o campo Volume corretamente.", 400
            item.projeto_id = projeto_id
            item.nome = nome
            item.volume = volume
            db.session.commit()
        elif item.tipo == 'packlist':
            projeto_id = request.form.get('projeto_id')
            ordem_id = request.form.get('ordem_id')
            material_id = request.form.get('material_id', '')
            sistema = request.form.get('sistema', '')
            pendente = request.form.get('pendente', 'Sem') == 'Com' if 'pendente' in request.form else False
            
            if not validar_projeto_id(projeto_id) or not validar_numero_inteiro(ordem_id):
                return "Projeto ID deve ser no formato XXX-XXXXXXX-XX, e Ordem ID deve ser número inteiro.", 400
            if not material_id:
                return "Material ID é obrigatório para packlist.", 400
            if not validar_numero_inteiro(material_id):
                return "Material ID deve ser um número inteiro.", 400
            
            item.projeto_id = projeto_id
            item.ordem_id = ordem_id
            item.material_id = material_id
            item.sistema = sistema
            item.nome = f"Packlist Ordem {ordem_id}"
            item.pendente = pendente
            db.session.commit()
        
        return redirect(url_for('celula', celula_id=item.celula_id))
    
    return render_template('editar_item.html', item=item)

@app.route('/remover_item/<int:item_id>')
def remover_item(item_id):
    item = db.session.get(Item, item_id)
    if not item:
        return jsonify({'status': 'error', 'message': 'Item não encontrado'}), 404
    celula_id = item.celula_id
    
    current_timestamp = datetime.now()
    
    if item.tipo in ['caixa', 'pallet']:
        packlists_no_container = Item.query.filter_by(container_id=item.id, tipo='packlist').all()
        for packlist in packlists_no_container:
            packlist.data_removido = current_timestamp
            for p_item in packlist.packlist_items:
                p_item.data_removido = current_timestamp
        item.data_removido = current_timestamp
        message = f'{item.tipo.capitalize()} removida com sucesso!'
    elif item.tipo == 'packlist':
        item.data_removido = current_timestamp
        for p_item in item.packlist_items:
            p_item.data_removido = current_timestamp
        message = 'Packlist removida com sucesso!'
    
    db.session.commit()
    
    return jsonify({'status': 'success', 'redirect': url_for('celula', celula_id=celula_id), 'message': message})

@app.route('/mover_container/<int:container_id>', methods=['POST'])
def mover_container(container_id):
    container = db.session.get(Item, container_id)
    if not container or container.tipo not in ['caixa', 'pallet'] or container.data_removido:
        return jsonify({'status': 'error', 'message': f'{container.tipo.capitalize() if container else "Container"} não encontrado ou inválido'}), 404
    
    nova_celula_id = request.form.get('nova_celula_id')
    nova_celula = db.session.get(Celula, nova_celula_id)
    if not nova_celula:
        return jsonify({'status': 'error', 'message': 'Célula de destino não encontrada'}), 404
    
    if nova_celula_id == str(container.celula_id):
        return jsonify({'status': 'error', 'message': f'O {container.tipo} já está nesta célula'}), 400
    
    container.celula_id = nova_celula_id
    packlists = Item.query.filter_by(container_id=container_id, tipo='packlist', data_removido=None).all()
    for packlist in packlists:
        packlist.celula_id = nova_celula_id
    
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'redirect': url_for('celula', celula_id=nova_celula_id),
        'message': f'{container.tipo.capitalize()} movido com sucesso!'
    })

@app.route('/resolver_pendencia/<int:item_id>', methods=['POST'])
def resolver_pendencia(item_id):
    item = db.session.get(Item, item_id)
    if not item:
        return jsonify({'status': 'error', 'message': 'Item não encontrado'}), 404
    if item.tipo != 'packlist':
        return jsonify({'status': 'error', 'message': 'Apenas packlists podem ter pendências resolvidas'}), 400
    if not item.pendente:
        return jsonify({'status': 'error', 'message': 'Este item não possui pendência'}), 400
    
    item.pendente = False
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Pendência resolvida com sucesso!',
        'redirect': url_for('celula', celula_id=item.celula_id)
    })

def criar_estoques_e_celulas():
    with app.app_context():
        db.create_all()
        if not Estoque.query.first():
            estoques = [
                Estoque(nome='Estoque A'),
                Estoque(nome='Estoque B'),
                Estoque(nome='Estoque C')
            ]
            db.session.add_all(estoques)
            db.session.commit()
            
            for estoque in Estoque.query.all():
                if estoque.nome == 'Estoque A':
                    linhas, colunas = 2, 4
                elif estoque.nome == 'Estoque B':
                    linhas, colunas = 5, 6
                elif estoque.nome == 'Estoque C':
                    linhas, colunas = 4, 10
                
                for linha in range(linhas):
                    for coluna in range(colunas):
                        celula = Celula(estoque_id=estoque.id, linha=linha, coluna=coluna)
                        db.session.add(celula)
            db.session.commit()

criar_estoques_e_celulas()

if __name__ == '__main__':
    app.run(host='localhost', port=5010, debug=True)