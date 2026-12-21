import re
import sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, render_template
from database import get_db, init_db

app = Flask(__name__)

TABLES = {
    'brands': ['name', 'country', 'premium'],
    'clients': ['full_name', 'phone', 'email', 'car_number'],
    'repairs': ['title', 'brand_id', 'client_id', 'price', 'days', 'start_date']
}

TOURS_SELECT = '''
SELECT repairs.*, brands.name AS brand_name, clients.full_name AS client_name
FROM repairs
JOIN brands ON brands.id = repairs.brand_id
LEFT JOIN clients ON clients.id = repairs.client_id
'''


LETTERS = 'АВЕКМНОРСТУХ'
LATIN_TO_CYR = str.maketrans('ABEKMHOPCTYX', LETTERS)
NAME_RE = re.compile(r'^[A-Za-zА-Яа-яЁё\- ]+$')
PHONE_RE = re.compile(r'^\+?\d{10,15}$')
EMAIL_RE = re.compile(r'^[\w.+-]+@[\w-]+(\.[\w-]+)+$')
PLATE_RE = re.compile('^[' + LETTERS + r']\d{3}[' + LETTERS + r']{2}\d{2,3}$')

LABELS = {
    'name': 'Название',
    'country': 'Страна производства',
    'premium': 'Премиум',
    'full_name': 'ФИО',
    'phone': 'Телефон',
    'email': 'Email',
    'car_number': 'Госномер',
    'title': 'Название работ',
    'brand_id': 'Марка',
    'client_id': 'Клиент',
    'price': 'Цена',
    'days': 'Срок',
    'start_date': 'Дата приёма'
}


def check_text(value, label, min_len, max_len):
    if not isinstance(value, str):
        return None, f'{label}: нужна строка'
    value = ' '.join(value.split())
    if len(value) < min_len or len(value) > max_len:
        return None, f'{label}: от {min_len} до {max_len} символов'
    return value, None


def to_int(value, label):
    try:
        if isinstance(value, bool):
            raise ValueError
        if isinstance(value, float) and not value.is_integer():
            raise ValueError
        return int(value), None
    except (ValueError, TypeError):
        return None, f'{label}: нужно целое число'


def v_name(value, conn):
    return check_text(value, 'Название', 2, 50)


def v_country(value, conn):
    value, err = check_text(value, 'Страна производства', 2, 50)
    if err:
        return None, err
    if not NAME_RE.match(value):
        return None, 'Страна производства: только буквы'
    return value, None


def v_premium(value, conn):
    value, err = to_int(value, 'Премиум')
    if err or value not in (0, 1):
        return None, 'Премиум: должно быть 0 или 1'
    return value, None


def v_full_name(value, conn):
    value, err = check_text(value, 'ФИО', 5, 100)
    if err:
        return None, err
    if not NAME_RE.match(value) or len(value.split()) < 2:
        return None, 'ФИО: минимум два слова, только буквы'
    return value, None


def v_phone(value, conn):
    if not isinstance(value, str):
        return None, 'Телефон: нужна строка'
    value = re.sub(r'[ ()\-]', '', value)
    if not PHONE_RE.match(value):
        return None, 'Телефон: от 10 до 15 цифр, можно с плюсом в начале'
    return value, None


def v_email(value, conn):
    value, err = check_text(value, 'Email', 5, 100)
    if err:
        return None, err
    value = value.lower()
    if not EMAIL_RE.match(value):
        return None, 'Email: неверный формат'
    return value, None


def v_car_number(value, conn):
    if not isinstance(value, str):
        return None, 'Госномер: нужна строка'
    value = value.replace(' ', '').upper().translate(LATIN_TO_CYR)
    if not PLATE_RE.match(value):
        return None, 'Госномер: формат А123ВС46'
    return value, None


def v_title(value, conn):
    return check_text(value, 'Название работ', 2, 100)


def v_brand_id(value, conn):
    value, err = to_int(value, 'Марка')
    if err:
        return None, err
    if conn.execute('SELECT 1 FROM brands WHERE id = ?', (value,)).fetchone() is None:
        return None, 'Марка: такой марки нет'
    return value, None


def v_client_id(value, conn):
    value, err = to_int(value, 'Клиент')
    if err:
        return None, err
    if conn.execute('SELECT 1 FROM clients WHERE id = ?', (value,)).fetchone() is None:
        return None, 'Клиент: такого клиента нет'
    return value, None


def v_price(value, conn):
    try:
        if isinstance(value, bool):
            raise ValueError
        value = round(float(value), 2)
    except (ValueError, TypeError):
        return None, 'Цена: нужно число'
    if value <= 0 or value > 10000000:
        return None, 'Цена: от 0.01 до 10000000'
    return value, None


def v_days(value, conn):
    value, err = to_int(value, 'Срок')
    if err:
        return None, err
    if value < 1 or value > 365:
        return None, 'Срок: от 1 до 365 дней'
    return value, None


def v_start_date(value, conn):
    try:
        date = datetime.strptime(str(value), '%Y-%m-%d')
    except ValueError:
        return None, 'Дата приёма: формат ГГГГ-ММ-ДД'
    if date.year < 2000 or date.year > 2100:
        return None, 'Дата приёма: год от 2000 до 2100'
    return date.strftime('%Y-%m-%d'), None


CHECKS = {
    'name': v_name, 'country': v_country, 'premium': v_premium,
    'full_name': v_full_name, 'phone': v_phone, 'email': v_email, 'car_number': v_car_number,
    'title': v_title, 'brand_id': v_brand_id, 'client_id': v_client_id,
    'price': v_price, 'days': v_days, 'start_date': v_start_date
}

UNIQUE_MESSAGES = {
    'brands.name': 'Такая марка уже есть',
    'clients.email': 'Клиент с таким email уже есть',
    'clients.car_number': 'Клиент с таким госномером уже есть'
}


def validate(table, data, conn, partial):
    if not isinstance(data, dict):
        return None, 'Нужно передать JSON-объект'
    clean = {}
    for f in TABLES[table]:
        if f not in data:
            if partial or f == 'client_id':
                continue
            return None, f'Поле «{LABELS[f]}» обязательно'
        value = data[f]
        if f == 'client_id' and value in (None, ''):
            clean[f] = None
            continue
        if value is None or value == '':
            return None, f'Поле «{LABELS[f]}» обязательно'
        value, err = CHECKS[f](value, conn)
        if err:
            return None, err
        clean[f] = value
    return clean, None


def integrity_message(error):
    text = str(error)
    for key, message in UNIQUE_MESSAGES.items():
        if key in text:
            return message
    return 'Ошибка данных: ' + text


@app.route('/')
def index():
    return render_template('index.html')


def get_all(table):
    conn = get_db()
    if table == 'repairs':
        rows = conn.execute(TOURS_SELECT + ' ORDER BY repairs.id').fetchall()
    else:
        rows = conn.execute(f'SELECT * FROM {table} ORDER BY id').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


def get_one(table, item_id):
    conn = get_db()
    if table == 'repairs':
        row = conn.execute(TOURS_SELECT + ' WHERE repairs.id = ?', (item_id,)).fetchone()
    else:
        row = conn.execute(f'SELECT * FROM {table} WHERE id = ?', (item_id,)).fetchone()
    conn.close()
    if row is None:
        return jsonify({'error': 'Не найдено'}), 404
    return jsonify(dict(row))


def create(table):
    conn = get_db()
    clean, error = validate(table, request.get_json(silent=True), conn, False)
    if error:
        conn.close()
        return jsonify({'error': error}), 400
    fields = list(clean.keys())
    try:
        cur = conn.execute(
            f'INSERT INTO {table} ({", ".join(fields)}) VALUES ({", ".join("?" * len(fields))})',
            [clean[f] for f in fields])
        conn.commit()
        new_id = cur.lastrowid
    except sqlite3.IntegrityError as e:
        conn.close()
        return jsonify({'error': integrity_message(e)}), 400
    conn.close()
    response = get_one(table, new_id)
    response.status_code = 201
    return response


def update(table, item_id):
    conn = get_db()
    if conn.execute(f'SELECT 1 FROM {table} WHERE id = ?', (item_id,)).fetchone() is None:
        conn.close()
        return jsonify({'error': 'Не найдено'}), 404
    clean, error = validate(table, request.get_json(silent=True), conn, True)
    if error:
        conn.close()
        return jsonify({'error': error}), 400
    if not clean:
        conn.close()
        return jsonify({'error': 'Нет данных для обновления'}), 400
    fields = list(clean.keys())
    try:
        conn.execute(
            f'UPDATE {table} SET {", ".join(f + " = ?" for f in fields)} WHERE id = ?',
            [clean[f] for f in fields] + [item_id])
        conn.commit()
    except sqlite3.IntegrityError as e:
        conn.close()
        return jsonify({'error': integrity_message(e)}), 400
    conn.close()
    return get_one(table, item_id)


def delete(table, item_id):
    conn = get_db()
    try:
        cur = conn.execute(f'DELETE FROM {table} WHERE id = ?', (item_id,))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Нельзя удалить: есть связанные записи'}), 400
    conn.close()
    if cur.rowcount == 0:
        return jsonify({'error': 'Не найдено'}), 404
    return jsonify({'message': 'Удалено'})


@app.route('/api/brands', methods=['GET'])
def brands_list():
    return get_all('brands')


@app.route('/api/brands/<int:item_id>', methods=['GET'])
def brands_get(item_id):
    return get_one('brands', item_id)


@app.route('/api/brands', methods=['POST'])
def brands_create():
    return create('brands')


@app.route('/api/brands/<int:item_id>', methods=['PUT'])
def brands_update(item_id):
    return update('brands', item_id)


@app.route('/api/brands/<int:item_id>', methods=['DELETE'])
def brands_delete(item_id):
    return delete('brands', item_id)


@app.route('/api/clients', methods=['GET'])
def clients_list():
    return get_all('clients')


@app.route('/api/clients/<int:item_id>', methods=['GET'])
def clients_get(item_id):
    return get_one('clients', item_id)


@app.route('/api/clients', methods=['POST'])
def clients_create():
    return create('clients')


@app.route('/api/clients/<int:item_id>', methods=['PUT'])
def clients_update(item_id):
    return update('clients', item_id)


@app.route('/api/clients/<int:item_id>', methods=['DELETE'])
def clients_delete(item_id):
    return delete('clients', item_id)


@app.route('/api/repairs', methods=['GET'])
def repairs_list():
    return get_all('repairs')


@app.route('/api/repairs/<int:item_id>', methods=['GET'])
def repairs_get(item_id):
    return get_one('repairs', item_id)


@app.route('/api/repairs', methods=['POST'])
def repairs_create():
    return create('repairs')


@app.route('/api/repairs/<int:item_id>', methods=['PUT'])
def repairs_update(item_id):
    return update('repairs', item_id)


@app.route('/api/repairs/<int:item_id>', methods=['DELETE'])
def repairs_delete(item_id):
    return delete('repairs', item_id)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
